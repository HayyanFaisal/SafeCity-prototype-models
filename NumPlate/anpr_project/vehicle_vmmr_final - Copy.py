"""
Vehicle VMMR v13.0 - Always display color (even low confidence)
================================================================
- CLIP for color (always shows prediction)
- ConvNeXt for Make/Model
- Only cars, buses, trucks tracked.
- Box is green if color_conf > 0.2 AND model_conf > 0.4, else orange.
"""

import os
import cv2
import torch
import numpy as np
import csv
import time
from datetime import datetime
from typing import List, Tuple
from ultralytics import YOLO
import timm
from torchvision import transforms
from PIL import Image
from scipy.optimize import linear_sum_assignment
from transformers import CLIPProcessor, CLIPModel

# =================== CONFIGURATION ===================
VIDEO_PATH = "video.mp4"
OUTPUT_VIDEO = "output_vmmr.mp4"
CSV_LOG = "vehicle_log.csv"
SUMMARY_CSV = "vehicle_summary.csv"

SKIP_FRAMES = 2
CONFIDENCE = 0.25
DEVICE = 'cuda' if torch.cuda.is_available() else 'cpu'
MIN_VEHICLE_HEIGHT = 40
MIN_HITS_BEFORE_CLASSIFY = 10

TRACK_IOU_THRESHOLD = 0.3
TRACK_MAX_AGE = 30
TRACK_DRAW_MAX_MISSED = 5

MAKE_MODEL_PATH = "models/make_model/fold1.pth"

# CLIP color classes
COLOR_NAMES = ['black', 'blue', 'brown', 'green', 'grey', 'orange', 'pink', 'purple', 'red', 'silver', 'white', 'yellow']
COLOR_PROMPTS = [f"a photo of a {c} car" for c in COLOR_NAMES]
# =====================================================

# -------------------- Tracker (unchanged) --------------------
def iou(box_a, box_b) -> float:
    xa = max(box_a[0], box_b[0])
    ya = max(box_a[1], box_b[1])
    xb = min(box_a[2], box_b[2])
    yb = min(box_a[3], box_b[3])
    inter = max(0.0, xb - xa) * max(0.0, yb - ya)
    area_a = max(0.0, box_a[2] - box_a[0]) * max(0.0, box_a[3] - box_a[1])
    area_b = max(0.0, box_b[2] - box_b[0]) * max(0.0, box_b[3] - box_b[1])
    denom = area_a + area_b - inter
    return inter / denom if denom > 0 else 0.0

class Track:
    _next_id = 1
    def __init__(self, bbox: Tuple[float, float, float, float], frame_idx: int):
        self.id = Track._next_id
        Track._next_id += 1
        self.bbox = bbox
        self.time_since_update = 0
        self.hits = 1
        self.first_frame = frame_idx
        self.last_frame = frame_idx
        
        self.color = None
        self.color_conf = 0.0
        self.make_model = None
        self.model_conf = 0.0
        self.best_crop = None
        self.best_crop_score = 0.0
        self.is_classified = False
        
        self.kf = cv2.KalmanFilter(8, 4)
        self.kf.transitionMatrix = np.eye(8, dtype=np.float32)
        for i in range(4):
            self.kf.transitionMatrix[i, i + 4] = 1.0
        self.kf.measurementMatrix = np.eye(4, 8, dtype=np.float32)
        self.kf.processNoiseCov = np.eye(8, dtype=np.float32) * 1e-2
        self.kf.measurementNoiseCov = np.eye(4, dtype=np.float32) * 1e-1
        cx, cy, w, h = self._to_cxcywh(bbox)
        self.kf.statePost = np.array([cx, cy, w, h, 0, 0, 0, 0], dtype=np.float32).reshape(8, 1)

    @staticmethod
    def _to_cxcywh(bbox):
        x1, y1, x2, y2 = bbox
        return (x1 + x2) / 2.0, (y1 + y2) / 2.0, x2 - x1, y2 - y1
    
    @staticmethod
    def _to_xyxy(cx, cy, w, h):
        return cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0

    def predict(self):
        pred = self.kf.predict()
        cx, cy, w, h = float(pred[0]), float(pred[1]), float(pred[2]), float(pred[3])
        self.bbox = self._to_xyxy(cx, cy, max(w, 1.0), max(h, 1.0))
        self.time_since_update += 1
        return self.bbox

    def update(self, bbox: Tuple[float, float, float, float], frame_idx: int):
        cx, cy, w, h = self._to_cxcywh(bbox)
        meas = np.array([[cx], [cy], [w], [h]], dtype=np.float32)
        self.kf.correct(meas)
        self.bbox = bbox
        self.time_since_update = 0
        self.hits += 1
        self.last_frame = frame_idx

class IoUTracker:
    def __init__(self, iou_threshold=TRACK_IOU_THRESHOLD, max_age=TRACK_MAX_AGE):
        self.tracks: List[Track] = []
        self.all_tracks: List[Track] = []
        self.iou_threshold = iou_threshold
        self.max_age = max_age

    def update(self, detections: List[Tuple[float, float, float, float]], frame_idx: int) -> List[Track]:
        for t in self.tracks:
            t.predict()
        if not self.tracks:
            for d in detections:
                self.tracks.append(Track(d, frame_idx))
            return self.tracks
        if not detections:
            active = [t for t in self.tracks if t.time_since_update <= self.max_age]
            self.tracks = active
            return self.tracks
        
        num_tracks, num_dets = len(self.tracks), len(detections)
        cost_matrix = np.zeros((num_tracks, num_dets), dtype=np.float32)
        for i, t in enumerate(self.tracks):
            for j, d in enumerate(detections):
                iou_val = iou(t.bbox, d)
                cx_t, cy_t = (t.bbox[0]+t.bbox[2])/2, (t.bbox[1]+t.bbox[3])/2
                cx_d, cy_d = (d[0]+d[2])/2, (d[1]+d[3])/2
                dist = np.sqrt((cx_t-cx_d)**2 + (cy_t-cy_d)**2)
                diag_t = np.sqrt((t.bbox[2]-t.bbox[0])**2 + (t.bbox[3]-t.bbox[1])**2)
                diag_d = np.sqrt((d[2]-d[0])**2 + (d[3]-d[1])**2)
                avg_diag = max((diag_t + diag_d) / 2.0, 1e-5)
                norm_dist = dist / avg_diag
                cost_matrix[i, j] = (1.0 - iou_val) + 0.4 * norm_dist
        
        row_ind, col_ind = linear_sum_assignment(cost_matrix)
        matched_tracks, matched_dets = set(), set()
        MAX_COST = 2.0
        for r, c in zip(row_ind, col_ind):
            if cost_matrix[r, c] <= MAX_COST:
                self.tracks[r].update(detections[c], frame_idx)
                matched_tracks.add(r); matched_dets.add(c)
        for j, d in enumerate(detections):
            if j not in matched_dets:
                self.tracks.append(Track(d, frame_idx))
        self.tracks = [t for t in self.tracks if t.time_since_update <= self.max_age]
        return self.tracks

# -------------------------------------------------------------

# -------------------- VMMR Classifier (ConvNeXt + CLIP) --------------------
class VehicleClassifier:
    def __init__(self, device: str = 'cuda'):
        self.device = device
        
        print("[INFO] Loading YOLOv8n (Vehicle Detection)...")
        self.detector = YOLO("yolov8n.pt")
        
        # --- Load ConvNeXt for Make/Model ---
        print(f"[INFO] Loading Make/Model Classifier from local: {MAKE_MODEL_PATH}")
        checkpoint = torch.load(MAKE_MODEL_PATH, map_location='cpu')
        if 'model_state_dict' in checkpoint:
            state_dict = checkpoint['model_state_dict']
        else:
            state_dict = checkpoint
        
        raw_state_dict = {}
        for k, v in state_dict.items():
            if k.startswith('backbone.'):
                new_k = k[9:]
            else:
                new_k = k
            raw_state_dict[new_k] = v

        if 'head.weight' in raw_state_dict:
            num_classes = raw_state_dict['head.weight'].shape[0]
        elif 'head.fc.weight' in raw_state_dict:
            num_classes = raw_state_dict['head.fc.weight'].shape[0]
        else:
            num_classes = 397
        print(f"[INFO] Detected {num_classes} classes from checkpoint.")

        self.model = timm.create_model('convnext_base', pretrained=False, num_classes=num_classes)

        final_state_dict = {}
        for k, v in raw_state_dict.items():
            if k == 'head.weight':
                final_state_dict['head.1.weight'] = v
            elif k == 'head.bias':
                final_state_dict['head.1.bias'] = v
            elif k == 'head.norm.weight':
                final_state_dict['head.0.weight'] = v
            elif k == 'head.norm.bias':
                final_state_dict['head.0.bias'] = v
            else:
                final_state_dict[k] = v

        missing, unexpected = self.model.load_state_dict(final_state_dict, strict=False)
        if missing:
            print(f"[WARNING] Missing keys: {missing[:5]}... (total {len(missing)})")
        if unexpected:
            print(f"[WARNING] Unexpected keys: {unexpected[:5]}... (total {len(unexpected)})")
        
        self.model.to(device)
        self.model.eval()
        
        self.transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406],
                                 std=[0.229, 0.224, 0.225])
        ])
        
        # --- Load CLIP for Color ---
        print("[INFO] Loading CLIP model for color classification...")
        self.clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32").to(device)
        self.clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        self.clip_model.eval()
        self.color_texts = COLOR_PROMPTS
        print(f"[INFO] Color classes: {COLOR_NAMES}")
        print("[INFO] All models loaded successfully!")

    @torch.no_grad()
    def classify_model(self, crop_bgr: np.ndarray):
        """Returns (class_id, class_conf) for make/model."""
        if crop_bgr is None or crop_bgr.size == 0:
            return None, 0.0
        img_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
        img_tensor = self.transform(img_rgb).unsqueeze(0).to(self.device)
        outputs = self.model(img_tensor)
        probs = torch.softmax(outputs, dim=1)
        conf, idx = torch.max(probs, dim=1)
        return idx.item(), conf.item()

    @torch.no_grad()
    def classify_color(self, crop_bgr: np.ndarray):
        """Returns (color_name, confidence) using CLIP zero-shot."""
        if crop_bgr is None or crop_bgr.size == 0:
            return None, 0.0
        img_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(img_rgb)
        
        inputs = self.clip_processor(
            text=self.color_texts,
            images=pil_img,
            return_tensors="pt",
            padding=True
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        outputs = self.clip_model(**inputs)
        logits_per_image = outputs.logits_per_image
        probs = torch.softmax(logits_per_image, dim=1)
        conf, idx = torch.max(probs, dim=1)
        color = COLOR_NAMES[idx.item()]
        return color, conf.item()

# -------------------------------------------------------------

# -------------------- Main (headless) --------------------
def main():
    print(f"[INFO] Using device: {DEVICE}")
    
    cap = cv2.VideoCapture(VIDEO_PATH)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open video: {VIDEO_PATH}")
        return
    fps = int(cap.get(cv2.CAP_PROP_FPS)) or 25
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"[INFO] Video: {width}x{height} @ {fps} FPS, {total_frames} frames")
    
    out_fps = max(1, int(fps / (SKIP_FRAMES + 1)))
    print(f"[INFO] Output video FPS set to {out_fps} (only processed frames).")
    
    classifier = VehicleClassifier(DEVICE)
    tracker = IoUTracker()
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(OUTPUT_VIDEO, fourcc, out_fps, (width, height))
    
    log_file = open(CSV_LOG, 'w', newline='', encoding='utf-8')
    log_writer = csv.writer(log_file)
    log_writer.writerow(['timestamp', 'frame', 'track_id', 'color', 'color_conf', 'model_class_id', 'model_conf'])
    
    frame_count = 0
    processed = 0
    start_time = time.time()
    
    print("[INFO] Processing video (headless). No preview window.")
    print("[INFO] Only cars, buses, and trucks are tracked.")
    print(f"[INFO] Color classification waits for ≥ {MIN_HITS_BEFORE_CLASSIFY} hits.")
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frame_count += 1
            
            if SKIP_FRAMES > 0 and (frame_count % (SKIP_FRAMES + 1) != 0):
                continue
            processed += 1
            
            results = classifier.detector(frame, conf=CONFIDENCE, device=DEVICE, verbose=False)
            det_boxes = []
            if results[0].boxes is not None:
                for box, cls_id in zip(results[0].boxes.xyxy.cpu().numpy(), results[0].boxes.cls.cpu().numpy()):
                    cls_id = int(cls_id)
                    if cls_id in [2, 5, 7]:
                        x1, y1, x2, y2 = map(float, box)
                        det_boxes.append((x1, y1, x2, y2))
            
            active_tracks = tracker.update(det_boxes, frame_count)
            
            annotated = frame.copy()
            for t in active_tracks:
                if t.time_since_update > TRACK_DRAW_MAX_MISSED:
                    continue
                x1, y1, x2, y2 = [int(max(0, v)) for v in t.bbox]
                x2, y2 = min(width, x2), min(height, y2)
                if x2 <= x1 or y2 <= y1:
                    continue
                
                if not t.is_classified:
                    h = y2 - y1
                    w = x2 - x1
                    if h >= MIN_VEHICLE_HEIGHT and x1 > 5 and y1 > 5 and x2 < width - 5 and y2 < height - 5:
                        area = w * h
                        if area > t.best_crop_score:
                            t.best_crop_score = area
                            t.best_crop = frame[y1:y2, x1:x2].copy()
                
                if (not t.is_classified) and t.best_crop is not None and t.hits >= MIN_HITS_BEFORE_CLASSIFY:
                    color, color_conf = classifier.classify_color(t.best_crop)
                    class_id, model_conf = classifier.classify_model(t.best_crop)
                    if color:
                        t.color, t.color_conf = color, color_conf
                        t.make_model = class_id
                        t.model_conf = model_conf
                        t.is_classified = True
                        log_writer.writerow([
                            datetime.now().isoformat(timespec='seconds'),
                            frame_count, t.id, color, f"{color_conf:.3f}", class_id, f"{model_conf:.3f}"
                        ])
                        log_file.flush()
                
                label_parts = [f"ID:{t.id}"]
                
                # --- v13 CHANGE: Always show the color if it's set, regardless of confidence ---
                if t.color:
                    label_parts.append(t.color)
                
                if t.make_model is not None and t.model_conf > 0.4:
                    label_parts.append(f"Class:{t.make_model}")
                
                label = " | ".join(label_parts)
                
                # Box color: Green if BOTH color and model have decent confidence, else orange.
                # We lower the color threshold to 0.2 so dark grey still turns green if confident enough.
                if t.is_classified and t.color_conf > 0.2 and t.model_conf > 0.4:
                    box_color = (0, 255, 0)
                elif t.is_classified:
                    box_color = (0, 165, 255)
                else:
                    box_color = (255, 200, 0)
                
                cv2.rectangle(annotated, (x1, y1), (x2, y2), box_color, 2)
                cv2.putText(annotated, label, (x1, max(15, y1 - 5)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
            
            cv2.putText(annotated, f"Tracks:{len(active_tracks)}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            out.write(annotated)
            
            if processed % 50 == 0:
                elapsed = time.time() - start_time
                print(f"[PROGRESS] Frame {processed}/{total_frames//(SKIP_FRAMES+1)} | Speed: {processed/elapsed:.1f} FPS")
    
    finally:
        cap.release()
        out.release()
        log_file.close()
        
        all_tracks = tracker.all_tracks + tracker.tracks
        classified_tracks = [t for t in all_tracks if t.is_classified]
        with open(SUMMARY_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['track_id', 'color', 'color_conf', 'model_class_id', 'model_conf', 'first_frame', 'last_frame'])
            for t in sorted(classified_tracks, key=lambda x: x.id):
                writer.writerow([
                    t.id, t.color, f"{t.color_conf:.3f}", t.make_model, f"{t.model_conf:.3f}",
                    t.first_frame, t.last_frame
                ])
        
        elapsed = time.time() - start_time
        print("\n" + "=" * 50)
        print("[SUCCESS] VMMR Completed")
        print(f"[INFO] Processed frames: {processed}")
        print(f"[INFO] Total unique tracks: {len(all_tracks)}")
        print(f"[INFO] Classified tracks: {len(classified_tracks)}")
        print(f"[INFO] Output video: {OUTPUT_VIDEO} (FPS: {out_fps})")
        print(f"[INFO] Detailed log: {CSV_LOG}")
        print(f"[INFO] Summary: {SUMMARY_CSV}")
        if DEVICE == 'cuda':
            print(f"[GPU] Peak VRAM: {torch.cuda.memory_allocated() / 1024**2:.2f} MB")
        print("=" * 50)

if __name__ == "__main__":
    main()