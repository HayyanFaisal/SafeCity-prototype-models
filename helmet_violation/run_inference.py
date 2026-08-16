"""
Helmet Violation Detection & Biker Tracking System (Enhanced Re-ID & Filtering)
================================================================================
Runs YOLO object detection with ByteTrack Multi-Object Tracking + Spatial Re-ID Association,
Temporal Soft-Voting Hysteresis, and Pedestrian/Static Displacement Filtering.

Resolves:
1. Track ID loss / UID fragmentation across frames (Canonical Track Re-ID Engine).
2. Outsider pedestrian false positives (Displacement & Velocity Vector Filter).
3. Helmet status flickering & contradictions (Temporal Soft-Voting & State Hysteresis).
4. Low-confidence violation false alarms (Violation Confidence Threshold Tuning).
"""

import os
import sys
import time
import argparse
import json
import csv
import math
from collections import defaultdict, deque

# Ensure User Site-Packages are in sys.path
user_site = os.path.expanduser(r'~\AppData\Roaming\Python\Python313\site-packages')
if os.path.exists(user_site) and user_site not in sys.path:
    sys.path.insert(0, user_site)

import cv2
import numpy as np
import torch
from ultralytics import YOLO

def parse_args():
    parser = argparse.ArgumentParser(description="Helmet Violation Detection & Multi-Object Tracking Engine")
    parser.add_argument("--model", type=str, default="helmet_model.pt", help="Path to YOLO model checkpoint")
    parser.add_argument("--source", type=str, default="video(1).mp4", help="Path to input video file")
    parser.add_argument("--output", type=str, default="output_helmet_detection.mp4", help="Path to output video file")
    parser.add_argument("--conf", type=float, default=0.25, help="Candidate detection confidence threshold")
    parser.add_argument("--violation-conf", type=float, default=0.38, help="Confirmed violation confidence threshold")
    parser.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu", help="Target device")
    parser.add_argument("--tracker", type=str, default="custom_bytetrack.yaml", help="Tracker config YAML file")
    parser.add_argument("--min-displacement", type=float, default=18.0, help="Min displacement in pixels to classify vehicle vs pedestrian")
    parser.add_argument("--reid-max-age", type=int, default=90, help="Max frame buffer to keep lost tracks for Re-ID association")
    parser.add_argument("--snapshot-dir", type=str, default="violations_detected", help="Directory for violation screenshots")
    parser.add_argument("--crop-margin", type=int, default=25, help="Pixel margin around cropped violator ROI")
    parser.add_argument("--no-snapshots", action="store_true", help="Disable saving violation snapshots")
    return parser.parse_args()

def compute_iou(box1, box2):
    """Computes Intersection over Union (IoU) between two bounding boxes [x1, y1, x2, y2]."""
    x1_1, y1_1, x2_1, y2_1 = box1
    x1_2, y1_2, x2_2, y2_2 = box2
    
    inter_x1 = max(x1_1, x1_2)
    inter_y1 = max(y1_1, y1_2)
    inter_x2 = min(x2_1, x2_2)
    inter_y2 = min(y2_1, y2_2)
    
    inter_w = max(0, inter_x2 - inter_x1)
    inter_h = max(0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h
    
    area1 = max(0, x2_1 - x1_1) * max(0, y2_1 - y1_1)
    area2 = max(0, x2_2 - x1_2) * max(0, y2_2 - y1_2)
    
    union_area = area1 + area2 - inter_area
    return inter_area / union_area if union_area > 0 else 0.0

class CanonicalTrack:
    def __init__(self, canonical_id, initial_raw_id, bbox, frame_idx, cls_id, class_name, confidence):
        self.canonical_id = canonical_id
        self.raw_ids = {initial_raw_id}
        self.last_raw_id = initial_raw_id
        
        x1, y1, x2, y2 = bbox
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        
        self.last_bbox = bbox
        self.last_centroid = (cx, cy)
        self.first_centroid = (cx, cy)
        self.last_seen_frame = frame_idx
        self.first_seen_frame = frame_idx
        self.total_frames_seen = 1
        
        # Motion history: deque of (frame_idx, cx, cy)
        self.centroid_history = deque(maxlen=60)
        self.centroid_history.append((frame_idx, cx, cy))
        self.velocity = (0.0, 0.0)  # (vx, vy) in px/frame
        
        # Classification history: deque of (class_name, confidence, frame_idx)
        self.cls_history = deque(maxlen=20)
        self.cls_history.append((class_name, confidence, frame_idx))
        
        self.smoothed_status = class_name
        self.is_violation = False
        self.is_pedestrian_or_static = False
        self.best_violation_snapshot = None

    def update(self, raw_id, bbox, frame_idx, class_name, confidence, violation_conf_thresh=0.38, min_disp=18.0):
        self.raw_ids.add(raw_id)
        self.last_raw_id = raw_id
        
        x1, y1, x2, y2 = bbox
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        
        # Velocity estimation
        dt = frame_idx - self.last_seen_frame
        if dt > 0 and self.last_centroid is not None:
            vx = (cx - self.last_centroid[0]) / dt
            vy = (cy - self.last_centroid[1]) / dt
            self.velocity = (0.8 * self.velocity[0] + 0.2 * vx, 0.8 * self.velocity[1] + 0.2 * vy)
            
        self.last_bbox = bbox
        self.last_centroid = (cx, cy)
        self.last_seen_frame = frame_idx
        self.total_frames_seen += 1
        self.centroid_history.append((frame_idx, cx, cy))
        
        # Record classification
        self.cls_history.append((class_name, confidence, frame_idx))
        
        # Compute total displacement
        total_disp = math.hypot(cx - self.first_centroid[0], cy - self.first_centroid[1])
        
        # Pedestrian / Static filter rule
        if self.total_frames_seen >= 12 and total_disp < min_disp:
            self.is_pedestrian_or_static = True
        else:
            self.is_pedestrian_or_static = False
            
        # Temporal Soft-Voting with Hysteresis
        if self.is_pedestrian_or_static:
            self.smoothed_status = "Pedestrian / Ignored"
            self.is_violation = False
            return
            
        w_helmet = 0.0
        w_no_helmet = 0.0
        no_helmet_conf_count = 0
        max_no_helmet_conf = 0.0
        
        for cname, conf, fidx in self.cls_history:
            weight = math.pow(conf, 1.2)
            if cname.lower() in ["with helmet", "helmet", "with_helmet"]:
                w_helmet += weight
            else:
                w_no_helmet += weight
                if conf >= violation_conf_thresh:
                    no_helmet_conf_count += 1
                if conf > max_no_helmet_conf:
                    max_no_helmet_conf = conf
                    
        # State Hysteresis Rule
        if w_no_helmet > w_helmet * 1.15 and no_helmet_conf_count >= 4 and max_no_helmet_conf >= violation_conf_thresh:
            self.smoothed_status = "NO HELMET"
            self.is_violation = True
        elif w_helmet >= w_no_helmet:
            self.smoothed_status = "With Helmet"
            self.is_violation = False
        # Else retain previous self.smoothed_status to avoid single-frame flickering

class CanonicalTrackManager:
    def __init__(self, reid_max_age=90, reid_dist_thresh=1.8, reid_iou_thresh=0.15):
        self.reid_max_age = reid_max_age
        self.reid_dist_thresh = reid_dist_thresh
        self.reid_iou_thresh = reid_iou_thresh
        
        self.raw_to_canonical = {}  # raw_id -> canonical_id
        self.active_tracks = {}     # canonical_id -> CanonicalTrack
        self.next_canonical_id = 1
        self.pedestrians_filtered_count = 0

    def process_detection(self, raw_id, bbox, frame_idx, class_name, confidence, violation_conf_thresh=0.38, min_disp=18.0):
        # 1. Existing direct raw mapping
        if raw_id in self.raw_to_canonical:
            cid = self.raw_to_canonical[raw_id]
            track = self.active_tracks[cid]
            track.update(raw_id, bbox, frame_idx, class_name, confidence, violation_conf_thresh, min_disp)
            return track

        # 2. Search inactive/lost tracks for Spatial & Trajectory Re-ID Match
        x1, y1, x2, y2 = bbox
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        w_box, h_box = (x2 - x1), (y2 - y1)
        avg_diag = math.hypot(w_box, h_box) or 1.0
        
        best_candidate_id = None
        best_score = -1.0

        for cid, candidate in list(self.active_tracks.items()):
            dt = frame_idx - candidate.last_seen_frame
            if dt <= 0 or dt > self.reid_max_age:
                continue
                
            # Compute IoU with candidate's last bbox
            iou = compute_iou(bbox, candidate.last_bbox)
            
            # Compute distance between candidate's last centroid & current centroid
            last_cx, last_cy = candidate.last_centroid
            dist = math.hypot(cx - last_cx, cy - last_cy)
            norm_dist = dist / avg_diag
            
            # Velocity predicted centroid distance
            pred_cx = last_cx + candidate.velocity[0] * dt
            pred_cy = last_cy + candidate.velocity[1] * dt
            pred_dist = math.hypot(cx - pred_cx, cy - pred_cy)
            
            # Matching score heuristic
            score = (0.5 * iou) + (0.3 * max(0.0, 1.0 - norm_dist / self.reid_dist_thresh)) + (0.2 * max(0.0, 1.0 - pred_dist / 100.0))
            
            is_valid_match = (iou >= self.reid_iou_thresh) or (norm_dist <= self.reid_dist_thresh) or (pred_dist <= 80.0 and norm_dist <= 2.5)
            
            if is_valid_match and score > best_score:
                best_score = score
                best_candidate_id = cid

        if best_candidate_id is not None and best_score >= 0.35:
            # Re-associate lost track!
            cid = best_candidate_id
            self.raw_to_canonical[raw_id] = cid
            track = self.active_tracks[cid]
            track.update(raw_id, bbox, frame_idx, class_name, confidence, violation_conf_thresh, min_disp)
            return track

        # 3. Spawn new Canonical Track
        cid = self.next_canonical_id
        self.next_canonical_id += 1
        
        new_track = CanonicalTrack(cid, raw_id, bbox, frame_idx, 0, class_name, confidence)
        self.raw_to_canonical[raw_id] = cid
        self.active_tracks[cid] = new_track
        return new_track

def draw_corner_rect(img, pt1, pt2, color, thickness=2, line_len=15):
    """Draws sleek modern bounding box with reinforced corners."""
    x1, y1 = pt1
    x2, y2 = pt2
    
    cv2.rectangle(img, (x1, y1), (x2, y2), color, thickness)
    cv2.line(img, (x1, y1), (x1 + line_len, y1), color, thickness + 1)
    cv2.line(img, (x1, y1), (x1, y1 + line_len), color, thickness + 1)
    cv2.line(img, (x2, y1), (x2 - line_len, y1), color, thickness + 1)
    cv2.line(img, (x2, y1), (x2, y1 + line_len), color, thickness + 1)
    cv2.line(img, (x1, y2), (x1 + line_len, y2), color, thickness + 1)
    cv2.line(img, (x1, y2), (x1, y2 - line_len), color, thickness + 1)
    cv2.line(img, (x2, y2), (x2 - line_len, y2), color, thickness + 1)
    cv2.line(img, (x2, y2), (x2, y2 - line_len), color, thickness + 1)

def draw_hud(frame, frame_idx, total_frames, fps, persistent_bikers_count, unique_violators_count, active_violation_id, filtered_pedestrians_count):
    """Draws top banner overlay with live persistent tracking telemetry."""
    h, w, _ = frame.shape
    overlay = frame.copy()
    
    banner_w, banner_h = 460, 160
    cv2.rectangle(overlay, (15, 15), (15 + banner_w, 15 + banner_h), (15, 15, 20), -1)
    cv2.rectangle(overlay, (15, 15), (15 + banner_w, 15 + banner_h), (60, 60, 70), 1)
    
    alpha = 0.78
    cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
    
    title_text = "HELMET VIOLATION & PERSISTENT TRACKER"
    cv2.putText(frame, title_text, (28, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (255, 255, 255), 2, cv2.LINE_AA)
    
    progress_pct = (frame_idx / total_frames * 100) if total_frames > 0 else 0
    stats_line1 = f"Progress: Frame {frame_idx}/{total_frames} ({progress_pct:.1f}%)"
    stats_line2 = f"GPU Speed: {fps:.1f} FPS"
    stats_line3 = f"Persistent Bikers Tracked: {persistent_bikers_count}"
    stats_line4 = f"UNIQUE VIOLATORS (NO HELMET): {unique_violators_count}"
    stats_line5 = f"Outsider/Pedestrian Filtered: {filtered_pedestrians_count}"
    
    cv2.putText(frame, stats_line1, (28, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (200, 200, 200), 1, cv2.LINE_AA)
    cv2.putText(frame, stats_line2, (28, 78), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (200, 200, 200), 1, cv2.LINE_AA)
    cv2.putText(frame, stats_line3, (28, 98), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 230, 120), 2, cv2.LINE_AA)
    
    viol_color = (0, 0, 255) if unique_violators_count > 0 else (200, 200, 200)
    cv2.putText(frame, stats_line4, (28, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.48, viol_color, 2, cv2.LINE_AA)
    cv2.putText(frame, stats_line5, (28, 142), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (0, 180, 255), 1, cv2.LINE_AA)
    
    if active_violation_id > 0:
        alert_w, alert_h = 350, 48
        alert_x1 = w - alert_w - 20
        alert_y1 = 20
        alert_overlay = frame.copy()
        cv2.rectangle(alert_overlay, (alert_x1, alert_y1), (alert_x1 + alert_w, alert_y1 + alert_h), (0, 0, 180), -1)
        cv2.addWeighted(alert_overlay, 0.8, frame, 0.2, 0, frame)
        cv2.rectangle(frame, (alert_x1, alert_y1), (alert_x1 + alert_w, alert_y1 + alert_h), (0, 0, 255), 2)
        cv2.putText(frame, f"! ACTIVE VIOLATION (ID #{active_violation_id}) !", (alert_x1 + 15, alert_y1 + 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.50, (255, 255, 255), 2, cv2.LINE_AA)

def crop_violator_roi(raw_frame, bbox, margin=25):
    """Crops violator ROI with margin padding."""
    fh, fw, _ = raw_frame.shape
    x1, y1, x2, y2 = bbox
    cx1 = max(0, x1 - margin)
    cy1 = max(0, y1 - margin)
    cx2 = min(fw, x2 + margin)
    cy2 = min(fh, y2 + margin)
    return raw_frame[cy1:cy2, cx1:cx2]

def main():
    args = parse_args()
    
    print("=" * 70)
    print("   HELMET VIOLATION DETECTION & RE-ID TRACKING ENGINE v2.0")
    print("=" * 70)
    print(f"[+] Model checkpoint      : {args.model}")
    print(f"[+] Source video          : {args.source}")
    print(f"[+] Output video          : {args.output}")
    print(f"[+] Tracker Config        : {args.tracker}")
    print(f"[+] Detection Conf        : {args.conf}")
    print(f"[+] Violation Conf Thresh : {args.violation_conf}")
    print(f"[+] Min Displacement (px) : {args.min_displacement}")
    print(f"[+] Re-ID Buffer Frames   : {args.reid_max_age}")
    print(f"[+] Target Device         : {args.device}")
    
    if not os.path.exists(args.model):
        print(f"[!] Error: Model file '{args.model}' not found.")
        sys.exit(1)
        
    if not os.path.exists(args.source):
        print(f"[!] Error: Source video file '{args.source}' not found.")
        sys.exit(1)

    save_snapshots = not args.no_snapshots
    unique_violators_dir = os.path.join(args.snapshot_dir, "unique_violators")
    full_frames_dir = os.path.join(args.snapshot_dir, "full_frames")
    
    if save_snapshots:
        os.makedirs(args.snapshot_dir, exist_ok=True)
        os.makedirs(unique_violators_dir, exist_ok=True)
        os.makedirs(full_frames_dir, exist_ok=True)

    print("\n[+] Loading YOLO Model Checkpoint...")
    model = YOLO(args.model)
    print(f"[+] Model loaded successfully. Classes: {model.names}")

    cap = cv2.VideoCapture(args.source)
    if not cap.isOpened():
        print(f"[!] Error: Could not open video file {args.source}")
        sys.exit(1)

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    video_fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"[+] Video Properties: {width}x{height} @ {video_fps:.2f} FPS ({total_frames} total frames)")

    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(args.output, fourcc, video_fps, (width, height))

    # Initialize Canonical Track Manager & Buffers
    track_manager = CanonicalTrackManager(reid_max_age=args.reid_max_age)
    canonical_trajectories = defaultdict(lambda: deque(maxlen=35))
    unique_violators_best = {}  # canonical_id -> best snapshot dict
    violation_records = []
    
    frame_idx = 0
    cum_with_helmet_boxes = 0
    cum_no_helmet_boxes = 0
    filtered_pedestrians_count = 0
    
    start_time = time.time()
    current_fps = 0.0

    print("\n[+] Executing Re-ID Persistent Tracking & Soft-Voting Inference...")
    print("-" * 70)

    try:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
                
            frame_idx += 1
            t_frame_start = time.perf_counter()
            raw_frame_copy = frame.copy()
            
            # Run YOLO Multi-Object Tracking
            results = model.track(frame, persist=True, tracker=args.tracker, conf=args.conf, device=args.device, verbose=False)[0]
            
            active_violation_id = 0

            if results.boxes is not None and len(results.boxes) > 0:
                boxes = results.boxes
                has_ids = boxes.id is not None
                track_ids = boxes.id.int().tolist() if has_ids else [None] * len(boxes)
                
                for i, box in enumerate(boxes):
                    cls_id = int(box.cls[0])
                    conf = float(box.conf[0])
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                    raw_id = track_ids[i]
                    class_name = model.names.get(cls_id, f"Class {cls_id}")
                    
                    if raw_id is None:
                        continue
                        
                    # Process through Canonical Track Manager (Re-ID + Displacement + Soft-Voting)
                    track = track_manager.process_detection(
                        raw_id=raw_id,
                        bbox=[x1, y1, x2, y2],
                        frame_idx=frame_idx,
                        class_name=class_name,
                        confidence=conf,
                        violation_conf_thresh=args.violation_conf,
                        min_disp=args.min_displacement
                    )
                    
                    cid = track.canonical_id
                    cx, cy = int((x1 + x2) / 2), int((y1 + y2) / 2)
                    canonical_trajectories[cid].append((cx, cy))
                    
                    if track.is_pedestrian_or_static:
                        filtered_pedestrians_count += 1
                        # Draw dim blue label for pedestrian/static noise
                        color = (200, 150, 50)
                        label = f"ID #{cid} | Pedestrian/Static"
                        draw_corner_rect(frame, (x1, y1), (x2, y2), color, thickness=1, line_len=10)
                        cv2.putText(frame, label, (x1, max(15, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.40, color, 1, cv2.LINE_AA)
                        continue

                    # Process Rider
                    if track.is_violation:
                        cum_no_helmet_boxes += 1
                        color = (0, 0, 235)  # Crimson Red
                        label = f"ID #{cid} | NO HELMET {conf:.2f}"
                        active_violation_id = cid

                        # Record best-confidence snapshot per unique canonical violator ID
                        crop_img = crop_violator_roi(raw_frame_copy, [x1, y1, x2, y2], margin=args.crop_margin)
                        if cid not in unique_violators_best or conf > unique_violators_best[cid]["confidence"]:
                            unique_violators_best[cid] = {
                                "track_id": cid,
                                "frame": frame_idx,
                                "timestamp_sec": round(frame_idx / video_fps, 2),
                                "confidence": round(conf, 4),
                                "bbox": [x1, y1, x2, y2],
                                "crop_img": crop_img,
                                "annotated_frame": frame.copy()
                            }

                        violation_records.append({
                            "frame": frame_idx,
                            "timestamp_sec": round(frame_idx / video_fps, 2),
                            "track_id": cid,
                            "confidence": round(conf, 4),
                            "bbox": [x1, y1, x2, y2]
                        })
                    else:
                        cum_with_helmet_boxes += 1
                        color = (0, 220, 100)  # Emerald Green
                        label = f"ID #{cid} | With Helmet {conf:.2f}"

                    # Draw Motion Trajectory Trail
                    if len(canonical_trajectories[cid]) > 1:
                        pts = np.hstack(canonical_trajectories[cid]).astype(np.int32).reshape((-1, 1, 2))
                        cv2.polylines(frame, [pts], isClosed=False, color=color, thickness=2)

                    # Draw Sleek Corner Rect & Label Tag
                    draw_corner_rect(frame, (x1, y1), (x2, y2), color, thickness=2, line_len=15)
                    (txt_w, txt_h), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 2)
                    tag_y1 = max(0, y1 - txt_h - 10)
                    cv2.rectangle(frame, (x1, tag_y1), (x1 + txt_w + 10, tag_y1 + txt_h + 8), color, -1)
                    cv2.putText(frame, label, (x1 + 5, tag_y1 + txt_h + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 2, cv2.LINE_AA)

            # FPS calculation
            t_frame_end = time.perf_counter()
            frame_dt = t_frame_end - t_frame_start
            if frame_dt > 0:
                inst_fps = 1.0 / frame_dt
                current_fps = 0.9 * current_fps + 0.1 * inst_fps if current_fps > 0 else inst_fps

            # Draw HUD
            unique_violators_count = len(unique_violators_best)
            total_canonical_bikers = len(track_manager.active_tracks)
            draw_hud(frame, frame_idx, total_frames, current_fps, total_canonical_bikers, unique_violators_count, active_violation_id, filtered_pedestrians_count)

            out.write(frame)

            if frame_idx % 50 == 0 or frame_idx == total_frames:
                elapsed = time.time() - start_time
                avg_fps = frame_idx / elapsed if elapsed > 0 else 0.0
                eta_sec = (total_frames - frame_idx) / avg_fps if avg_fps > 0 else 0
                pct = (frame_idx / total_frames) * 100
                print(f"[>] Frame {frame_idx:4d}/{total_frames} ({pct:5.1f}%) | "
                      f"Speed: {current_fps:5.1f} FPS (Avg {avg_fps:5.1f}) | "
                      f"Canonical Bikers: {total_canonical_bikers:3d} | Violators: {unique_violators_count:2d} | "
                      f"ETA: {eta_sec:4.0f}s", flush=True)

    except KeyboardInterrupt:
        print("\n[!] Processing interrupted by user.")

    finally:
        cap.release()
        out.release()
        total_time = time.time() - start_time
        overall_avg_fps = frame_idx / total_time if total_time > 0 else 0

        if save_snapshots:
            for cid, vinfo in unique_violators_best.items():
                crop_filename = f"unique_violator_id{cid:03d}_f{vinfo['frame']:04d}_conf{int(vinfo['confidence']*100)}.jpg"
                crop_path = os.path.join(unique_violators_dir, crop_filename)
                if vinfo["crop_img"].size > 0:
                    cv2.imwrite(crop_path, vinfo["crop_img"])
                
                full_filename = f"frame_{vinfo['frame']:04d}_violator_id{cid:03d}.jpg"
                full_path = os.path.join(full_frames_dir, full_filename)
                cv2.imwrite(full_path, vinfo["annotated_frame"])

        print("-" * 70)
        print("   INFERENCE & MULTI-OBJECT TRACKING COMPLETED")
        print("-" * 70)
        print(f"[+] Total Processed Frames       : {frame_idx} / {total_frames}")
        print(f"[+] Total Duration               : {total_time:.2f} seconds")
        print(f"[+] Average Speed                : {overall_avg_fps:.2f} FPS")
        print(f"[+] Persistent Bikers Tracked    : {len(track_manager.active_tracks)}")
        print(f"[+] UNIQUE HELMET VIOLATORS      : {len(unique_violators_best)}")
        print(f"[+] Pedestrian/Static Ignored    : {filtered_pedestrians_count} detections")
        print(f"[+] Total Box Detections         : With Helmet={cum_with_helmet_boxes}, Without Helmet={cum_no_helmet_boxes}")
        print(f"[+] Debounced Screenshots Saved  : {len(unique_violators_best)} unique violator images")
        print(f"[+] Output Video Saved           : {args.output}")

        report_data = {
            "model_path": args.model,
            "source_video": args.source,
            "output_video": args.output,
            "tracker": args.tracker,
            "confidence_threshold": args.conf,
            "violation_confidence_threshold": args.violation_conf,
            "device": args.device,
            "total_frames_processed": frame_idx,
            "total_video_frames": total_frames,
            "execution_time_seconds": round(total_time, 2),
            "average_fps": round(overall_avg_fps, 2),
            "total_unique_bikers_tracked": len(track_manager.active_tracks),
            "total_unique_helmet_violators": len(unique_violators_best),
            "total_pedestrian_static_filtered": filtered_pedestrians_count,
            "total_with_helmet_box_detections": cum_with_helmet_boxes,
            "total_without_helmet_box_detections": cum_no_helmet_boxes,
            "unique_violators": [
                {
                    "track_id": cid,
                    "best_frame": vinfo["frame"],
                    "timestamp_sec": vinfo["timestamp_sec"],
                    "confidence": vinfo["confidence"],
                    "bbox": vinfo["bbox"],
                    "crop_image": f"unique_violators/unique_violator_id{cid:03d}_f{vinfo['frame']:04d}_conf{int(vinfo['confidence']*100)}.jpg"
                }
                for cid, vinfo in sorted(unique_violators_best.items())
            ]
        }

        report_json_path = "inference_report.json"
        with open(report_json_path, "w") as f:
            json.dump(report_data, f, indent=4)
        print(f"[+] Summary JSON Report          : {report_json_path}")

        csv_log_path = "violations_log.csv"
        with open(csv_log_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["frame", "timestamp_sec", "track_id", "confidence", "bbox"])
            writer.writeheader()
            writer.writerows(violation_records)
        print(f"[+] Violations CSV Log           : {csv_log_path}")
        print("=" * 70)

if __name__ == "__main__":
    main()
