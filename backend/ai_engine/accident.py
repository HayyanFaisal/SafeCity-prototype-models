"""
Accident & Collision Detection AI Module
Identifies road traffic accidents, collisions, and hazardous incidents.
"""
import os
import cv2
import torch
import numpy as np
from ultralytics import YOLO
from backend.config import MODELS, DEVICE, HALF_PRECISION, CROPS_DIR

class AccidentDetector:
    def __init__(self):
        self.device = DEVICE
        self.half = HALF_PRECISION
        self.model = None
        self._load_model()

    def _load_model(self):
        model_path = MODELS["accident_detector"]
        if os.path.exists(model_path):
            print(f"[AccidentEngine] Loading accident model from: {model_path} on {self.device}")
            try:
                self.model = YOLO(model_path)
                print(f"[AccidentEngine] Loaded accident model successfully with classes: {self.model.names}")
            except Exception as e:
                print(f"[AccidentEngine] Error loading accident model: {e}")
        else:
            print(f"[AccidentEngine] Model not found at {model_path}")

    def process_frame(self, frame, conf=0.25):
        """
        Runs accident & collision detection on a frame.
        Returns: annotated_frame, list_of_accidents
        """
        accidents = []
        if self.model is None or frame is None:
            return frame, accidents

        annotated = frame.copy()
        
        try:
            results = self.model(
                frame,
                conf=conf,
                device=self.device,
                verbose=False,
                imgsz=640
            )

            if results and len(results) > 0 and results[0].boxes is not None:
                boxes = results[0].boxes.xyxy.cpu().numpy().astype(int)
                confs = results[0].boxes.conf.cpu().numpy()

                for i, (box, c) in enumerate(zip(boxes, confs)):
                    x1, y1, x2, y2 = box
                    x1, y1 = max(0, x1), max(0, y1)
                    x2, y2 = min(frame.shape[1], x2), min(frame.shape[0], y2)

                    if (x2 > x1) and (y2 > y1):
                        snapshot_filename = f"accident_freeze_{int(x1)}_{int(y1)}.jpg"
                        snapshot_path = os.path.join(CROPS_DIR, snapshot_filename)
                        crop = frame[y1:y2, x1:x2]
                        if crop.size > 0:
                            cv2.imwrite(snapshot_path, crop)

                        accidents.append({
                            "bbox": [int(x1), int(y1), int(x2), int(y2)],
                            "severity": "Critical Multi-Vehicle Collision" if c > 0.5 else "Moderate Impact Hazard",
                            "confidence": float(c),
                            "snapshot": f"/static/crops/{snapshot_filename}"
                        })

                        # Pulsing Red Visual Box
                        cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 0, 255), 3)
                        alert_tag = f"CRITICAL ACCIDENT DETECTED! ({c:.0%})"
                        cv2.rectangle(annotated, (x1, y1 - 28), (x1 + len(alert_tag) * 11, y1), (0, 0, 255), -1)
                        cv2.putText(annotated, alert_tag, (x1 + 4, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
        except Exception as e:
            print(f"[AccidentEngine] Detection error: {e}")

        return annotated, accidents
