"""
ANPR AI Module: YOLO Plate Detector + fast-plate-ocr + CLAHE/Lanczos Enhancement
"""
import os
import cv2
import re
import torch
import numpy as np
from collections import defaultdict, deque
from ultralytics import YOLO
from backend.config import MODELS, DEVICE, HALF_PRECISION, CROPS_DIR

class ANPREngine:
    def __init__(self):
        self.device = DEVICE
        self.half = HALF_PRECISION
        self.model = None
        self.ocr_recognizer = None
        self.plate_track_cache = {} # hash/bbox -> (best_text, best_conf, crop_path)
        self._load_models()

    def _load_models(self):
        model_path = MODELS["plate_detector"]
        if os.path.exists(model_path):
            print(f"[ANPR] Loading plate detector from: {model_path} on {self.device}")
            try:
                self.model = YOLO(model_path)
                print("[ANPR] Loaded plate detector successfully.")
            except Exception as e:
                print(f"[ANPR] Error loading YOLO plate model: {e}")
        else:
            print(f"[ANPR] Plate model not found at {model_path}")

        # Load fast-plate-ocr
        try:
            from fast_plate_ocr import LicensePlateRecognizer
            self.ocr_recognizer = LicensePlateRecognizer(MODELS["ocr_model_name"])
            print("[ANPR] Loaded fast-plate-ocr engine successfully.")
        except Exception as e:
            print(f"[ANPR] fast-plate-ocr could not be loaded: {e}")
            self.ocr_recognizer = None

    def enhance_plate_crop(self, crop):
        """Applies Lanczos upscaling and CLAHE for high-accuracy OCR."""
        if crop is None or crop.size == 0:
            return crop
        h, w = crop.shape[:2]
        if h < 64:
            scale = 64.0 / float(h)
            new_w = max(1, int(w * scale))
            crop = cv2.resize(crop, (new_w, 64), interpolation=cv2.INTER_LANCZOS4)
        
        # Apply CLAHE on luminance
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        enhanced_gray = clahe.apply(gray)
        return cv2.cvtColor(enhanced_gray, cv2.COLOR_GRAY2BGR)

    def run_ocr(self, crop_bgr):
        """Runs fast-plate-ocr on the plate crop."""
        if crop_bgr is None or crop_bgr.size == 0 or crop_bgr.shape[0] < 8 or crop_bgr.shape[1] < 15:
            return "", 0.0

        if self.ocr_recognizer is not None:
            try:
                enhanced = self.enhance_plate_crop(crop_bgr)
                rgb = cv2.cvtColor(enhanced, cv2.COLOR_BGR2RGB)
                preds = self.ocr_recognizer.run(rgb, return_confidence=True)
                for pred in preds:
                    plate_text = getattr(pred, "plate", "")
                    char_probs = getattr(pred, "char_probs", None)
                    conf = float(np.mean(char_probs)) if char_probs is not None and len(char_probs) > 0 else 0.0
                    
                    if plate_text and len(plate_text) >= 3:
                        clean = re.sub(r"[^A-Za-z0-9]", "", plate_text.upper())
                        if len(clean) >= 3:
                            return clean, conf
            except Exception as e:
                pass

        # Fallback if crop is too small or fast_plate_ocr is unavailable
        return "UNKNOWN", 0.0

    def process_frame(self, frame, conf=0.25):
        """
        Runs plate detection and OCR on a frame.
        Returns: annotated_frame, list_of_detected_plates
        """
        detected_plates = []
        if self.model is None or frame is None:
            return frame, detected_plates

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
                    
                    if x2 <= x1 + 10 or y2 <= y1 + 5:
                        continue

                    plate_crop = frame[y1:y2, x1:x2]
                    plate_text, ocr_conf = self.run_ocr(plate_crop)

                    if not plate_text or plate_text == "UNKNOWN":
                        # If OCR didn't catch on small crop, check nearby cache or mark Plate
                        plate_text = "PLATE"
                        ocr_conf = float(c)

                    # Save crop snapshot
                    crop_filename = f"crop_plate_{int(x1)}_{int(y1)}.jpg"
                    crop_path = os.path.join(CROPS_DIR, crop_filename)
                    if plate_crop.size > 0:
                        cv2.imwrite(crop_path, plate_crop)

                    detected_plates.append({
                        "bbox": [int(x1), int(y1), int(x2), int(y2)],
                        "confidence": float(c),
                        "plate_text": plate_text,
                        "ocr_conf": float(ocr_conf),
                        "crop_path": f"/static/crops/{crop_filename}"
                    })

                    # Visual HUD Draw
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 230, 118), 2)
                    label = f"{plate_text} ({ocr_conf:.0%})" if ocr_conf > 0 else plate_text
                    cv2.rectangle(annotated, (x1, y1 - 22), (x1 + len(label) * 11, y1), (0, 230, 118), -1)
                    cv2.putText(annotated, label, (x1 + 3, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 2)
        except Exception as e:
            print(f"[ANPR] Detection error: {e}")

        return annotated, detected_plates
