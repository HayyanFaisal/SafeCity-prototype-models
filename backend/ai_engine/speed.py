"""
Speed Estimation & Radar Module
Calculates real-time vehicle velocities via Planar Homography with sub-pixel smoothing
and dynamic speed limit enforcement.
"""
import os
import cv2
import math
import torch
import numpy as np
from collections import defaultdict, deque
from ultralytics import YOLO
from backend.config import (
    MODELS, DEVICE, HALF_PRECISION,
    HOMOGRAPHY_SOURCE_POINTS, HOMOGRAPHY_TARGET_METERS, DEFAULT_SPEED_LIMIT_KMH
)

class PixelSmoother:
    def __init__(self, alpha=0.35):
        self.alpha = alpha
        self.state = None

    def update(self, raw_px):
        if self.state is None:
            self.state = (float(raw_px[0]), float(raw_px[1]))
        else:
            a = self.alpha
            self.state = (
                a * raw_px[0] + (1 - a) * self.state[0],
                a * raw_px[1] + (1 - a) * self.state[1],
            )
        return self.state

class TrackState:
    def __init__(self, track_id: int, cls_name: str, t: float):
        self.id = int(track_id)
        self.cls_name = cls_name
        self.first_seen = float(t)
        self.last_seen = float(t)
        self.pixel_history = deque(maxlen=25)
        self.world_history = deque(maxlen=64)
        self.speed_kmh = 0.0
        self.smoother = PixelSmoother()

    def update(self, t: float, raw_pixel, H):
        self.last_seen = float(t)
        smoothed_pixel = self.smoother.update(raw_pixel)
        
        # Homography projection
        p = np.array([smoothed_pixel[0], smoothed_pixel[1], 1.0], dtype=np.float64)
        q = H @ p
        if abs(q[2]) < 1e-9:
            return
        
        wx, wy = q[0] / q[2], q[1] / q[2]
        if not np.isfinite(wx) or not np.isfinite(wy):
            return

        self.pixel_history.append(smoothed_pixel)
        self.world_history.append((float(t), float(wx), float(wy)))

        # Find reference sample in window [t - 0.8s, t - 0.35s]
        if len(self.world_history) >= 2:
            target_t = t - 0.6
            ref = self.world_history[0]
            for sample in self.world_history:
                if sample[0] <= target_t:
                    ref = sample
                else:
                    break
            
            dt = t - ref[0]
            if dt >= 0.15:
                dist_m = math.hypot(wx - ref[1], wy - ref[2])
                inst_speed_kmh = (dist_m / dt) * 3.6
                
                # Filter noise
                if inst_speed_kmh < 1.0:
                    inst_speed_kmh = 0.0
                elif inst_speed_kmh > 180.0:
                    inst_speed_kmh = self.speed_kmh

                if self.speed_kmh == 0.0:
                    self.speed_kmh = inst_speed_kmh
                else:
                    self.speed_kmh = 0.65 * self.speed_kmh + 0.35 * inst_speed_kmh

class SpeedEstimator:
    def __init__(self):
        self.device = DEVICE
        self.half = HALF_PRECISION
        self.speed_limit_kmh = DEFAULT_SPEED_LIMIT_KMH
        self.model = None
        self.homography_matrix = None
        self.tracks = {}
        self._init_homography()
        self._load_model()

    def _init_homography(self):
        # 1920x1080 Calibration Quad
        src = np.array(HOMOGRAPHY_SOURCE_POINTS, dtype=np.float32)
        dst = np.array(HOMOGRAPHY_TARGET_METERS, dtype=np.float32)
        self.homography_matrix, _ = cv2.findHomography(src, dst)

    def _load_model(self):
        model_path = MODELS["speed_detector"]
        if os.path.exists(model_path):
            print(f"[SpeedRadar] Loading vehicle detector from: {model_path} on {self.device}")
            try:
                self.model = YOLO(model_path)
            except Exception as e:
                print(f"[SpeedRadar] Error loading YOLO speed detector: {e}")

    def set_speed_limit(self, new_limit: float):
        """Allows the security officer to dynamically adjust the overspeed threshold."""
        self.speed_limit_kmh = float(new_limit)
        print(f"[SpeedRadar] Speed limit updated to: {self.speed_limit_kmh} km/h")

    def process_frame(self, frame, video_time, conf=0.35, orig_shape=(1080, 1920)):
        """
        Runs vehicle tracking and calculates speed using scaled coordinates.
        Returns: annotated_frame, list_of_tracked_vehicles
        """
        vehicles = []
        if self.model is None or frame is None:
            return frame, vehicles

        annotated = frame.copy()
        curr_h, curr_w = frame.shape[:2]
        calib_h, calib_w = orig_shape
        scale_x = calib_w / float(curr_w)
        scale_y = calib_h / float(curr_h)
        
        # Track vehicles (cars, motorcycles, buses, trucks: COCO classes 2, 3, 5, 7)
        try:
            results = self.model.track(
                frame,
                conf=conf,
                device=self.device,
                classes=[2, 3, 5, 7],
                persist=True,
                verbose=False,
                imgsz=640
            )

            if results and len(results) > 0 and results[0].boxes is not None and results[0].boxes.id is not None:
                boxes = results[0].boxes.xyxy.cpu().numpy()
                ids = results[0].boxes.id.cpu().numpy().astype(int)
                classes = results[0].boxes.cls.cpu().numpy().astype(int)

                for i, (box, cls_id) in enumerate(zip(boxes, classes)):
                    track_id = int(ids[i])
                    x1, y1, x2, y2 = box
                    
                    # Unscale bottom-center coordinate to 1920x1080 space
                    raw_cx = ((x1 + x2) / 2.0) * scale_x
                    raw_cy = float(y2) * scale_y

                    cls_name = {2: "Car", 3: "Motorcycle", 5: "Bus", 7: "Truck"}.get(cls_id, "Vehicle")
                    if track_id not in self.tracks:
                        self.tracks[track_id] = TrackState(track_id, cls_name, video_time)

                    track = self.tracks[track_id]
                    track.update(video_time, (raw_cx, raw_cy), self.homography_matrix)
                    speed_kmh = track.speed_kmh

                    is_overspeeding = speed_kmh > self.speed_limit_kmh and speed_kmh > 2.5
                    
                    vehicle_data = {
                        "track_id": track_id,
                        "class_name": cls_name,
                        "bbox": [int(x1), int(y1), int(x2), int(y2)],
                        "speed_kmh": round(speed_kmh, 1),
                        "is_overspeeding": is_overspeeding,
                        "speed_limit": self.speed_limit_kmh
                    }
                    vehicles.append(vehicle_data)

                    # Draw Visuals on Frame
                    color = (0, 0, 255) if is_overspeeding else (0, 230, 118)
                    cv2.rectangle(annotated, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
                    
                    # Speed Badge with 1 Decimal Precision
                    badge_text = f"ID:{track_id} | {speed_kmh:.1f} km/h"
                    if is_overspeeding:
                        badge_text += f" [OVERSPEED! >{self.speed_limit_kmh:.1f}]"
                        
                    cv2.rectangle(annotated, (int(x1), int(y1) - 24), (int(x1) + len(badge_text) * 10, int(y1)), color, -1)
                    cv2.putText(annotated, badge_text, (int(x1) + 4, int(y1) - 7), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (0, 0, 0) if not is_overspeeding else (255, 255, 255), 2)

                    # Draw Trajectory Tail (scaled back to current display resolution)
                    pts = [np.array([int(p[0] / scale_x), int(p[1] / scale_y)]) for p in list(track.pixel_history)[-12:]]
                    for p_idx in range(1, len(pts)):
                        cv2.line(annotated, tuple(pts[p_idx - 1]), tuple(pts[p_idx]), color, 2)
        except Exception as e:
            print(f"[SpeedRadar] Tracking error: {e}")

        return annotated, vehicles
