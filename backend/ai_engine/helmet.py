"""
Helmet Violation AI Module
Tracks motorcyclists and detects helmet compliance vs non-compliance with Canonical Re-ID.
Locks in decision context per track ID to eliminate per-frame flip-flops and duplicate alert spam.
"""
import os
import cv2
import torch
import numpy as np
from collections import defaultdict, deque
from ultralytics import YOLO
from backend.config import MODELS, DEVICE, HALF_PRECISION, CROPS_DIR

class HelmetTracker:
    def __init__(self):
        self.device = DEVICE
        self.half = HALF_PRECISION
        self.model = None
        self.track_votes = defaultdict(lambda: deque(maxlen=25))
        # Track context: track_id -> dict(locked, is_violation, crop_path, conf)
        self.track_context = {}
        self._load_model()

    def _load_model(self):
        model_path = MODELS["helmet_detector"]
        if os.path.exists(model_path):
            print(f"[HelmetEngine] Loading helmet detector from: {model_path} on {self.device}")
            try:
                self.model = YOLO(model_path)
            except Exception as e:
                print(f"[HelmetEngine] Error loading helmet model: {e}")

    def process_frame(self, frame, conf=0.25):
        """
        Runs helmet compliance tracking on a frame.
        Maintains temporal context per rider track ID.
        Returns: annotated_frame, list_of_biker_detections
        """
        bikers = []
        if self.model is None or frame is None:
            return frame, bikers

        annotated = frame.copy()
        
        try:
            results = self.model.track(
                frame,
                conf=conf,
                device=self.device,
                persist=True,
                verbose=False,
                imgsz=640
            )

            if results and len(results) > 0 and results[0].boxes is not None:
                boxes = results[0].boxes.xyxy.cpu().numpy().astype(int)
                ids = results[0].boxes.id.cpu().numpy().astype(int) if results[0].boxes.id is not None else []
                classes = results[0].boxes.cls.cpu().numpy().astype(int)
                confs = results[0].boxes.conf.cpu().numpy()
                names = results[0].names

                for i, (box, cls_id, c) in enumerate(zip(boxes, classes, confs)):
                    track_id = int(ids[i]) if i < len(ids) else i + 1
                    cls_name = names.get(cls_id, str(cls_id)).lower()
                    
                    is_no_helmet = "no" in cls_name or "without" in cls_name
                    self.track_votes[track_id].append(is_no_helmet)

                    # Check context cache
                    cached = self.track_context.get(track_id)
                    is_confirmed_violation = False

                    if cached and cached.get("locked", False):
                        is_confirmed_violation = cached["is_violation"]
                    else:
                        # Majority vote over history
                        votes = self.track_votes[track_id]
                        vote_ratio = sum(votes) / float(len(votes))
                        
                        # Once we have 4+ consistent observations, lock in the decision context
                        if len(votes) >= 4:
                            is_confirmed_violation = vote_ratio > 0.45
                            self.track_context[track_id] = {
                                "locked": True,
                                "is_violation": is_confirmed_violation,
                                "conf": float(c)
                            }
                        else:
                            is_confirmed_violation = is_no_helmet

                    x1, y1, x2, y2 = box
                    x1, y1 = max(0, x1), max(0, y1)
                    x2, y2 = min(frame.shape[1], x2), min(frame.shape[0], y2)

                    # Save rider crop snapshot if violation
                    rider_crop_filename = f"crop_rider_{track_id}.jpg"
                    rider_crop_path = os.path.join(CROPS_DIR, rider_crop_filename)
                    if is_confirmed_violation and (x2 > x1) and (y2 > y1):
                        if not os.path.exists(rider_crop_path):
                            rider_crop = frame[y1:y2, x1:x2]
                            if rider_crop.size > 0:
                                cv2.imwrite(rider_crop_path, rider_crop)

                    biker_data = {
                        "track_id": track_id,
                        "bbox": [int(x1), int(y1), int(x2), int(y2)],
                        "raw_class": cls_name,
                        "is_violation": is_confirmed_violation,
                        "confidence": float(c),
                        "rider_crop": f"/static/crops/{rider_crop_filename}" if is_confirmed_violation else None
                    }
                    bikers.append(biker_data)

                    # Visual HUD Draw
                    color = (0, 0, 255) if is_confirmed_violation else (0, 230, 118)
                    status_text = "NO HELMET!" if is_confirmed_violation else "Helmet OK"
                    label = f"ID:{track_id} | {status_text}"
                    
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                    cv2.rectangle(annotated, (x1, y1 - 22), (x1 + len(label) * 11, y1), color, -1)
                    cv2.putText(annotated, label, (x1 + 3, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255) if is_confirmed_violation else (0, 0, 0), 2)

        except Exception as e:
            print(f"[HelmetEngine] Tracking error: {e}")

        return annotated, bikers
