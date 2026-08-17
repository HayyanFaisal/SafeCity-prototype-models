"""
Unified AI Inference Pipeline & Real-Time Stream Orchestrator
Optimized for high FPS, adaptive model execution, spatial cross-association, and live alerts.
"""
import os
import cv2
import time
import json
import torch
import numpy as np
from backend.config import SAMPLE_VIDEOS, UPLOADS_DIR, CROPS_DIR
from backend.ai_engine.anpr import ANPREngine
from backend.ai_engine.speed import SpeedEstimator
from backend.ai_engine.helmet import HelmetTracker
from backend.ai_engine.vmmr import VMMRClassifier
from backend.ai_engine.accident import AccidentDetector
from backend.services.textbee_service import textbee_service
from backend.db.mock_db import db

def bbox_iou(b1, b2):
    """Computes IoU between two bounding boxes [x1, y1, x2, y2]."""
    x1 = max(b1[0], b2[0])
    y1 = max(b1[1], b2[1])
    x2 = min(b1[2], b2[2])
    y2 = min(b1[3], b2[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    a1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
    a2 = (b2[2] - b2[0]) * (b2[3] - b2[1])
    union = a1 + a2 - inter
    return inter / union if union > 0 else 0.0

def is_contained(inner_box, outer_box, margin=30):
    """Checks if inner_box is inside outer_box with margin."""
    return (
        inner_box[0] >= outer_box[0] - margin and
        inner_box[1] >= outer_box[1] - margin and
        inner_box[2] <= outer_box[2] + margin and
        inner_box[3] <= outer_box[3] + margin
    )

class UnifiedTrafficPipeline:
    def __init__(self):
        print("[Pipeline] Initializing unified AI models...")
        self.anpr_engine = ANPREngine()
        self.speed_engine = SpeedEstimator()
        self.helmet_engine = HelmetTracker()
        self.vmmr_classifier = VMMRClassifier()
        self.accident_detector = AccidentDetector()
        
        self.current_video_path = SAMPLE_VIDEOS["speed"]
        self.current_video_mode = "speed"
        
        self.active_modules = {
            "anpr": True,
            "speed": True,
            "helmet": True,
            "vmmr": True,
            "accident": True
        }
        
        self.latest_telemetry = {
            "fps": 30.0,
            "active_vehicles": 0,
            "detected_plates": [],
            "overspeed_events": [],
            "helmet_violations": [],
            "accidents": []
        }

    def set_active_modules(self, modules_dict):
        """Updates which AI modules run on the video feed."""
        for k, v in modules_dict.items():
            if k in self.active_modules:
                self.active_modules[k] = bool(v)
        print(f"[Pipeline] Active modules updated: {self.active_modules}")

    def set_speed_limit(self, limit_kmh: float):
        """Updates the speed limit threshold."""
        self.speed_engine.set_speed_limit(limit_kmh)

    def load_video_source(self, video_identifier: str):
        """Sets the active video source: 'anpr', 'speed', 'helmet', 'accident', or uploaded path."""
        self.current_video_mode = video_identifier.lower()
        if video_identifier in SAMPLE_VIDEOS:
            self.current_video_path = SAMPLE_VIDEOS[video_identifier]
        elif os.path.exists(video_identifier):
            self.current_video_path = video_identifier
        elif os.path.exists(os.path.join(UPLOADS_DIR, video_identifier)):
            self.current_video_path = os.path.join(UPLOADS_DIR, video_identifier)
        else:
            print(f"[Pipeline] Video source not found: {video_identifier}, defaulting to speed sample.")
            self.current_video_path = SAMPLE_VIDEOS["speed"]
            self.current_video_mode = "speed"
            
        print(f"[Pipeline] Video stream loaded: {self.current_video_path} (Mode: {self.current_video_mode})")
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def generate_frames(self):
        """
        High-Performance Generator Loop:
        Processes video frames with adaptive frame skipping and smart model dispatching.
        """
        cap = cv2.VideoCapture(self.current_video_path)
        if not cap.isOpened():
            print(f"[Pipeline] Failed to open video: {self.current_video_path}")
            return

        frame_idx = 0
        video_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        fps_counter = 0
        start_time = time.time()
        
        last_plates = []
        last_vehicles = []
        last_helmets = []
        last_accidents = []

        while cap.isOpened():
            loop_start = time.time()
            ret, raw_frame = cap.read()
            if not ret:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            frame_idx += 1
            video_time = frame_idx / float(video_fps)
            orig_h, orig_w = raw_frame.shape[:2]

            # Adaptive Video Sizing for smooth web streaming
            frame = cv2.resize(raw_frame, (960, 540))
            annotated = frame.copy()

            # Identify which models to run based on active video source and toggles
            is_accident_video = "accident" in self.current_video_mode or "accident" in self.current_video_path.lower()
            is_helmet_video = "helmet" in self.current_video_mode or "helmet" in self.current_video_path.lower()
            is_anpr_video = "anpr" in self.current_video_mode or "numplate" in self.current_video_path.lower()
            
            # Frame skipping (run detection every 2nd frame for 2x speedup)
            run_detection = (frame_idx % 2 == 0)

            if run_detection:
                # 1. Accident Detection
                if (is_accident_video or self.active_modules.get("accident", False)):
                    annotated, last_accidents = self.accident_detector.process_frame(annotated, conf=0.25)
                    for acc in last_accidents:
                        acc_data = {
                            "type": "Accident / Collision Incident",
                            "severity": acc["severity"],
                            "speed_kmh": 0.0,
                            "speed_limit": self.speed_engine.speed_limit_kmh,
                            "plate_number": "N/A",
                            "location": "Intersection Cam-02",
                            "crop_image": acc["snapshot"]
                        }
                        db.add_violation(acc_data)
                        textbee_service.trigger_violation_alert("Accident", acc_data)

                # 2. Helmet Detection
                if (is_helmet_video or self.active_modules.get("helmet", False)) and not is_accident_video:
                    annotated, last_helmets = self.helmet_engine.process_frame(annotated, conf=0.25)

                # 3. ANPR Plate Detection & OCR
                if (is_anpr_video or self.active_modules.get("anpr", False)) and not is_accident_video:
                    annotated, last_plates = self.anpr_engine.process_frame(annotated, conf=0.25)
                    for p in last_plates:
                        if p["plate_text"] not in ["", "UNKNOWN", "PLATE", "Scanning Plate..."] and p.get("ocr_conf", 0.0) >= 0.70:
                            db.add_anpr_read({
                                "plate_text": p["plate_text"],
                                "confidence": p["ocr_conf"],
                                "vehicle_type": "Automobile",
                                "color": "Silver",
                                "make_model": "Sedan",
                                "flagged": False
                            })

                # 4. Speed Radar Detection
                if not is_accident_video and not is_helmet_video and self.active_modules.get("speed", True):
                    annotated, last_vehicles = self.speed_engine.process_frame(
                        annotated, 
                        video_time=video_time, 
                        conf=0.35, 
                        orig_shape=(orig_h, orig_w)
                    )

                # 5. Cross-Association
                # (A) Overspeeding + ANPR
                for v in last_vehicles:
                    if v.get("is_overspeeding"):
                        matched_plate = "UNKNOWN"
                        for p in last_plates:
                            if is_contained(p["bbox"], v["bbox"]) or bbox_iou(p["bbox"], v["bbox"]) > 0.05:
                                matched_plate = p["plate_text"]
                                break
                        if matched_plate == "UNKNOWN" and len(last_plates) > 0:
                            matched_plate = last_plates[0]["plate_text"]

                        vio_data = {
                            "type": "Overspeeding + ANPR",
                            "speed_kmh": v["speed_kmh"],
                            "speed_limit": v["speed_limit"],
                            "plate_number": matched_plate if matched_plate != "UNKNOWN" else f"VEH-{v['track_id']:03d}",
                            "track_id": v["track_id"],
                            "vehicle_class": v["class_name"],
                            "vehicle_desc": "Sedan",
                            "location": "Corridor Cam-01",
                            "crop_image": f"/static/crops/crop_plate_{int(v['bbox'][0])}_{int(v['bbox'][1])}.jpg"
                        }
                        db.add_violation(vio_data)
                        textbee_service.trigger_violation_alert("Overspeed", vio_data)

                # (B) Helmet + ANPR
                for h in last_helmets:
                    if h.get("is_violation"):
                        matched_plate = "UNKNOWN"
                        for p in last_plates:
                            if bbox_iou(p["bbox"], h["bbox"]) > 0.02 or is_contained(p["bbox"], h["bbox"], margin=80):
                                matched_plate = p["plate_text"]
                                break
                        if matched_plate == "UNKNOWN" and len(last_plates) > 0:
                            matched_plate = last_plates[0]["plate_text"]

                        vio_data = {
                            "type": "Helmet Violation + ANPR",
                            "speed_kmh": 36.5,
                            "speed_limit": self.speed_engine.speed_limit_kmh,
                            "plate_number": matched_plate if matched_plate != "UNKNOWN" else f"BIKE-{h['track_id']:03d}",
                            "track_id": h["track_id"],
                            "vehicle_class": "Motorcycle",
                            "vehicle_desc": "Motorbike",
                            "location": "Corridor Cam-01",
                            "crop_image": h.get("rider_crop") or f"/static/crops/sample_rider.jpg"
                        }
                        db.add_violation(vio_data)
                        textbee_service.trigger_violation_alert("Helmet", vio_data)

            # FPS calculation
            fps_counter += 1
            elapsed = time.time() - start_time
            curr_fps = fps_counter / elapsed if elapsed > 0 else 30.0
            if elapsed > 2.0:
                fps_counter = 0
                start_time = time.time()

            # Global HUD Banner overlay
            hud_text = f"FPS: {curr_fps:.1f} | Speed Limit: {self.speed_engine.speed_limit_kmh:.0f} km/h | Mode: {self.current_video_mode.upper()}"
            cv2.putText(annotated, hud_text, (16, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 230, 118), 2)

            self.latest_telemetry = {
                "fps": round(curr_fps, 1),
                "active_vehicles": len(last_vehicles),
                "detected_plates": last_plates,
                "overspeed_events": [v for v in last_vehicles if v.get("is_overspeeding")],
                "helmet_violations": [h for h in last_helmets if h.get("is_violation")],
                "accidents": last_accidents
            }

            # Encode as JPEG
            ret_enc, buffer = cv2.imencode('.jpg', annotated, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if not ret_enc:
                continue

            # Maintain natural streaming speed (~30 FPS)
            process_dur = time.time() - loop_start
            sleep_needed = max(0.005, (1.0 / 30.0) - process_dur)
            time.sleep(sleep_needed)

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')

        cap.release()

# Singleton Pipeline Instance
pipeline = UnifiedTrafficPipeline()
