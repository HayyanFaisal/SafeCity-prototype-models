"""
ANPR AI Module: YOLO Plate Detector + Tracking + fast-plate-ocr + Multi-Frame Consensus Voting
Prevents premature guessing on distant/blurry plates by gating OCR behind strict quality thresholds
and accumulating confidence-weighted votes over time.
"""
import os
import cv2
import re
import torch
import numpy as np
from collections import defaultdict
from ultralytics import YOLO
from backend.config import MODELS, DEVICE, HALF_PRECISION, CROPS_DIR

class ANPREngine:
    def __init__(self):
        self.device = DEVICE
        self.half = HALF_PRECISION
        self.model = None
        self.ocr_recognizer = None
        
        # Track context: track_id -> {
        #   'votes': {cand_str: accumulated_conf},
        #   'counts': {cand_str: hit_count},
        #   'best_text': str,
        #   'best_conf': float,
        #   'best_crop': np.ndarray,
        #   'crop_path': str,
        #   'locked': bool
        # }
        self.track_context = {}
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

    def enhance_plate_crop(self, crop_bgr):
        """Generates enhanced variants (Lanczos upscale + CLAHE + Unsharp Masking)."""
        if crop_bgr is None or crop_bgr.size == 0:
            return []
        
        target_h = 80
        h, w = crop_bgr.shape[:2]
        scale = target_h / float(max(1, h))
        new_w = max(1, int(w * scale))
        crop_up = cv2.resize(crop_bgr, (new_w, target_h), interpolation=cv2.INTER_LANCZOS4 if scale > 1 else cv2.INTER_AREA)

        # Variant 1: CLAHE
        gray = cv2.cvtColor(crop_up, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(gray)
        var1 = cv2.cvtColor(clahe, cv2.COLOR_GRAY2RGB)

        # Variant 2: Unsharp Mask Sharpening
        blurred = cv2.GaussianBlur(clahe, (0, 0), 1.0)
        sharp = cv2.addWeighted(clahe, 1.8, blurred, -0.8, 0)
        var2 = cv2.cvtColor(sharp, cv2.COLOR_GRAY2RGB)

        return [var1, var2]

    def run_ocr(self, crop_bgr):
        """Runs fast-plate-ocr with multi-variant enhancement and returns best candidate."""
        if self.ocr_recognizer is None or crop_bgr is None or crop_bgr.size == 0:
            return "", 0.0

        variants = self.enhance_plate_crop(crop_bgr)
        best_text, best_conf = "", 0.0

        for var_rgb in variants:
            try:
                preds = self.ocr_recognizer.run(var_rgb, return_confidence=True)
                for pred in preds:
                    raw = getattr(pred, "plate", "")
                    probs = getattr(pred, "char_probs", None)
                    conf = float(np.mean(probs)) if probs is not None and len(probs) > 0 else 0.0
                    clean = re.sub(r"[^A-Za-z0-9]", "", raw.upper())
                    
                    # Accept candidate if length 4-10 and confidence is better
                    if 4 <= len(clean) <= 10 and conf > best_conf:
                        best_text = clean
                        best_conf = conf
            except Exception:
                pass

        return best_text, best_conf

    def process_frame(self, frame, conf=0.25):
        """
        Runs tracked plate detection and robust multi-frame consensus OCR.
        Prevents premature guessing on distant/blurry crops.
        Returns: annotated_frame, list_of_detected_plates
        """
        detected_plates = []
        if self.model is None or frame is None:
            return frame, detected_plates

        annotated = frame.copy()
        frame_h, frame_w = frame.shape[:2]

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
                confs = results[0].boxes.conf.cpu().numpy()
                ids = results[0].boxes.id.cpu().numpy().astype(int) if results[0].boxes.id is not None else []

                for i, (box, c) in enumerate(zip(boxes, confs)):
                    track_id = int(ids[i]) if i < len(ids) else i + 1
                    x1, y1, x2, y2 = box
                    x1, y1 = max(0, x1), max(0, y1)
                    x2, y2 = min(frame_w, x2), min(frame_h, y2)
                    w, h = x2 - x1, y2 - y1

                    if w < 15 or h < 8:
                        continue

                    # Initialize track state if new
                    if track_id not in self.track_context:
                        self.track_context[track_id] = {
                            "votes": {},
                            "counts": {},
                            "best_text": None,
                            "best_conf": 0.0,
                            "crop_path": f"/static/crops/crop_plate_{track_id}.jpg",
                            "locked": False
                        }

                    t_state = self.track_context[track_id]
                    crop_filename = f"crop_plate_{track_id}.jpg"
                    disk_crop_path = os.path.join(CROPS_DIR, crop_filename)

                    # QUALITY GATE:
                    # Do not guess on blurry / tiny / distant crops (must be >= 36x14px and aspect 1.2 to 5.8)
                    aspect = float(w) / float(max(1, h))
                    is_high_quality_crop = (w >= 36 and h >= 14 and 1.2 <= aspect <= 5.8 and c >= 0.35)

                    if not t_state["locked"] and is_high_quality_crop:
                        plate_crop = frame[y1:y2, x1:x2]
                        if plate_crop.size > 0:
                            cand_text, cand_conf = self.run_ocr(plate_crop)

                            # Only accept confident reads (>= 0.70) into the voting pool
                            if cand_text and cand_conf >= 0.70:
                                t_state["votes"][cand_text] = t_state["votes"].get(cand_text, 0.0) + cand_conf
                                t_state["counts"][cand_text] = t_state["counts"].get(cand_text, 0) + 1

                                # Find current consensus winner
                                winner = max(t_state["votes"], key=lambda k: t_state["votes"][k])
                                avg_score = t_state["votes"][winner] / float(t_state["counts"][winner])
                                hit_count = t_state["counts"][winner]

                                t_state["best_text"] = winner
                                t_state["best_conf"] = avg_score

                                # Save clearest crop snapshot
                                if cand_conf >= t_state.get("highest_single_conf", 0.0):
                                    t_state["highest_single_conf"] = cand_conf
                                    cv2.imwrite(disk_crop_path, plate_crop)

                                # Lock in once strong consensus is achieved (conf >= 0.88 OR 2+ consistent reads >= 0.78)
                                if cand_conf >= 0.88 or (avg_score >= 0.78 and hit_count >= 2):
                                    t_state["locked"] = True

                    # Prepare display data
                    if t_state["best_text"] is not None:
                        display_text = t_state["best_text"]
                        display_conf = t_state["best_conf"]
                        status_label = f"ID:{track_id} | {display_text} ({display_conf:.0%})"
                        box_color = (0, 230, 118) # Confirmed Green
                    else:
                        display_text = "PLATE"
                        display_conf = float(c)
                        status_label = f"ID:{track_id} | Scanning Plate..."
                        box_color = (0, 191, 255) # Scanning Amber/Cyan

                    detected_plates.append({
                        "track_id": track_id,
                        "bbox": [int(x1), int(y1), int(x2), int(y2)],
                        "confidence": float(c),
                        "plate_text": display_text,
                        "ocr_conf": float(display_conf),
                        "is_locked": t_state["locked"],
                        "crop_path": t_state["crop_path"]
                    })

                    # Visual HUD Draw
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), box_color, 2)
                    cv2.rectangle(annotated, (x1, y1 - 22), (x1 + len(status_label) * 10, y1), box_color, -1)
                    cv2.putText(annotated, status_label, (x1 + 3, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 0, 0), 2)

        except Exception as e:
            print(f"[ANPR] Tracking error: {e}")

        return annotated, detected_plates
