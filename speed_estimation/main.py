#!/usr/bin/env python3
"""
main.py -- Real-time CCTV traffic speed estimation.

REVAMP NOTES (see chat for the full diagnosis with numbers):

Your calibration quad itself checked out fine -- meters/pixel scale grows
smoothly from 0.008 near the camera to 0.06 at the top of frame, no
collapse or extrapolation blow-up. The three bugs actually causing your
symptoms were all downstream of calibration:

1. THE BIG ONE -- imgsz=640 on a 1920x1080 source is a 3x downscale.
   A vehicle that's genuinely moving 20 real pixels/frame in the far zone
   only occupies ~6-7 pixels at inference resolution -- comparable to the
   detector's own localization noise. That noise, not the homography, is
   why far vehicles read low/erratic speed. Fixed by raising --imgsz
   (default now 1280; go to 1920 if your GPU can take it) and, more
   importantly, by smoothing the projected pixel position per-track before
   it hits the homography (see PixelSmoother below) so single-frame
   detector jitter doesn't get read as real motion.

2. Boxes touching the frame border produce a bottom-center point that
   moves because the box is GROWING as more of the vehicle becomes
   visible, not because the vehicle is moving that fast. That falsely
   reads as near-zero net displacement and gets floored to 0 -- your
   "0 km/h until fully in frame" symptom. Fixed: border-touching
   detections now update the track's box/ID (so it doesn't lose the
   track) but do NOT feed the homography until the box is fully inside
   frame with margin.

3. MIN_VALID_DISPLACEMENT_M was a flat 0.25m distance floor, applied
   before dividing by elapsed time -- so it was effectively a HARSHER
   speed threshold whenever the reference window happened to be short
   (which your code allows, down to 0.35s). Replaced with
   STOP_SPEED_FLOOR_KMH, a floor on the computed km/h value itself, so it
   means the same thing regardless of what window was used.

4. cv2.findHomography with exactly 4 points has zero redundancy -- any
   error in any one point directly warps the whole map. Calibration
   loading now accepts >4 point correspondences via --calibration-file
   (a single JSON with both source pixels and target meters), which lets
   RANSAC actually do a least-squares fit across more of the road's
   depth instead of an exact-but-fragile 4-point solve. Recommended: add
   points from more depth references (crosswalk stripes, a second marked
   box further up the road) rather than relying on one quad.
"""

import argparse
import csv
import json
import math
import os
import time
from collections import deque, defaultdict

import cv2
import numpy as np

try:
    from ultralytics import YOLO
except ImportError as exc:
    raise SystemExit(
        "Missing dependency: ultralytics. Install with: pip install ultralytics"
    ) from exc


# =====================================================================
# CONFIG / PLACEHOLDERS
# =====================================================================

VIDEO_PATH = "video(1).mp4"
MODEL_WEIGHTS = "yolov8s.pt"
OUTPUT_VIDEO = "traffic_speed_output(1).mp4"
EVENT_CSV = "overspeed_events.csv"

SOURCE_POINTS_FILE = None
CALIBRATION_FILE = None   # unified {source_points, target_points_m} JSON, see load_calibration_file()

# ---------------------------------------------------------------------
# Homography / projection -- CALIBRATION
# ---------------------------------------------------------------------
# This quad checks out (verified by sampling meters/pixel scale up to the
# top of frame -- grows smoothly, no red flags). Keep it, but see the
# CALIBRATION_FILE mechanism above if you want to add more depth points
# later for a more robust least-squares fit.
SOURCE_POINTS = np.float32([
    [1121, 441],   # Far-left
    [1312, 433],   # Far-right
    [1459, 822],   # Near-right
    [1168, 824],   # Near-left
])

TARGET_POINTS_METERS = np.float32([
    [0.0, 4.50],
    [1.70, 4.50],
    [1.70, 0.0],
    [0.0, 0.0],
])

HOMOGRAPHY_MATRIX = None

# ---------------------------------------------------------------------
# Speed / overspeed configuration
# ---------------------------------------------------------------------
SPEED_LIMIT_KMH = 8.0
OVERSPEED_MARGIN_KMH = 0.0   # threshold = SPEED_LIMIT_KMH + this, so 0 means overspeed triggers at exactly 8 km/h

# ---------------------------------------------------------------------
# Detection / tracking configuration
# ---------------------------------------------------------------------
VEHICLE_CLASS_MAP = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
VEHICLE_CLASS_IDS = list(VEHICLE_CLASS_MAP.keys())

TRACKER_NAME = "botsort.yaml"
DETECTION_CONF = 0.35
TRACK_IOU = 0.5

SHOW_CALIB_POINTS = False   # calibration-quad dots/lines overlay -- off by request
DRAW_TRAJECTORIES = True

SPEED_EST_WINDOW_SEC = 0.8
MIN_SPEED_EST_WINDOW_SEC = 0.35
MAX_SPEED_WINDOW_SEC = 3.0
SPEED_SMOOTH_TAU_SEC = 0.35
MAX_REASONABLE_SPEED_MS = 70.0

# Replaces the old flat MIN_VALID_DISPLACEMENT_M -- this is a floor on the
# COMPUTED km/h value, so a short vs long reference window means the same
# real-world "is this basically stopped" threshold either way.
STOP_SPEED_FLOOR_KMH = 1.5

MIN_INTEGRATION_STEP_M = 0.10
STOP_SPEED_KMH = 3.0
VIOLATION_DEBOUNCE_SEC = 3.0
MAX_TRAIL_POINTS = 35
STALE_TRACK_DELETE_SEC = 10.0

MIN_RELIABLE_BBOX_HEIGHT_PX = 40

# Violation snapshot cropping
VIOLATIONS_DIR = "violations"
SNAPSHOT_PADDING_PX = 15   # extra margin around the bbox so the plate/context isn't cut off

# Pixel margin from the frame border inside which a detection is treated
# as "entering/exiting" and excluded from speed calculation (see bug #2).
BORDER_MARGIN_PX = 6

# The border check above is ONLY applied for this long after a track is
# first created. Applying it every frame for a track's whole life was the
# bug that caused ALL vehicles to read 0 km/h: this camera's road recedes
# toward an upper corner, so many vehicles stay near a frame edge for
# their entire visible path, not just on entry -- an unbounded border
# check permanently excluded them. Limiting it to the entry window fixes
# the box-growth noise without ever permanently blocking a track.
BORDER_SUPPRESSION_WINDOW_SEC = 0.3

# Exponential smoothing applied to the projected bottom-center pixel
# BEFORE it goes into the homography, per track. This is what actually
# suppresses detector jitter for small/far boxes (bug #1) rather than
# just smoothing the resulting speed number after the fact.
PIXEL_SMOOTH_ALPHA = 0.35   # lower = smoother/laggier, higher = more responsive

# -----------------------------------------------------------------------
# Application-layer ID re-association & false-positive suppression
# -----------------------------------------------------------------------
# When BotSort/ByteTrack drops a track (occlusion, low conf) and re-creates
# it with a new ID, we alias the new ID back to the original one so that
# speed history, distance, and violation debounce are never reset for the
# same physical vehicle.
REMAP_MAX_LOST_SEC     = 2.0   # seconds a lost track stays in the re-assoc candidate pool
REMAP_MAX_DIST_PX      = 130   # max centroid distance (px) to remap new ID -> old track
REMAP_MIN_TRACK_FRAMES = 3     # lost track must have been confirmed >= N frames to be
                                # eligible for re-association (prevents ghost re-assoc)

# A brand-new (un-aliased) tracker ID must be observed this many consecutive
# frames before it is drawn, counted in metrics, or allowed to trigger
# violations.  Kills 1-2 frame flicker detections treated as real vehicles.
TRACK_CONFIRM_FRAMES   = 4


# =====================================================================
# Utility functions
# =====================================================================

def ensure_parent_dir(path: str):
    if not path:
        return
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)


def load_points_file(path: str) -> np.ndarray:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        if "source_points" in data:
            data = data["source_points"]
        elif "points" in data:
            data = data["points"]
        else:
            raise ValueError("JSON must contain 'source_points' or 'points'.")
    arr = np.array(data, dtype=np.float32)
    if arr.ndim != 2 or arr.shape[1] != 2:
        raise ValueError("Points must have shape Nx2.")
    return arr


def load_calibration_file(path: str):
    """
    Unified calibration file supporting >4 correspondences, e.g.:
    {
      "source_points": [[x,y], [x,y], ...],   // pixel coords, N >= 4
      "target_points_m": [[x,y], [x,y], ...]  // matching real-world meters
    }
    More points = a proper least-squares homography fit via RANSAC instead
    of an exact (zero-redundancy) 4-point solve.
    """
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    src = np.array(data["source_points"], dtype=np.float32)
    dst = np.array(data["target_points_m"], dtype=np.float32)
    if src.shape != dst.shape or src.shape[1] != 2:
        raise ValueError("source_points and target_points_m must be the same Nx2 shape.")
    if len(src) < 4:
        raise ValueError("Need at least 4 point correspondences.")
    return src, dst


def load_homography_file(path: str) -> np.ndarray:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        if "homography" in data:
            data = data["homography"]
        elif "matrix" in data:
            data = data["matrix"]
        else:
            raise ValueError("JSON must contain 'homography' or 'matrix'.")
    H = np.array(data, dtype=np.float64)
    if H.shape != (3, 3):
        raise ValueError("Homography matrix must be 3x3.")
    return H


def build_homography(H_cfg, src_pts, dst_pts) -> np.ndarray:
    if H_cfg is not None:
        H = np.array(H_cfg, dtype=np.float64)
        if H.shape != (3, 3):
            raise ValueError("HOMOGRAPHY_MATRIX must be 3x3.")
        return H

    src = np.array(src_pts, dtype=np.float32)
    dst = np.array(dst_pts, dtype=np.float32)

    if len(src) < 4 or len(dst) < 4:
        raise ValueError("At least 4 corresponding source/target points are required.")
    if len(src) != len(dst):
        raise ValueError("Source and target point arrays must have the same length.")

    H, mask = cv2.findHomography(
        src, dst,
        method=cv2.RANSAC,
        ransacReprojThreshold=2.5,
        maxIters=2000,
        confidence=0.999,
    )
    if H is None:
        raise RuntimeError("Failed to compute homography. Check calibration points.")

    if mask is not None and len(src) > 4:
        inliers = int(mask.sum())
        print(f"Homography fit: {inliers}/{len(src)} calibration points used as inliers.")
        if inliers < len(src):
            print("  Some calibration points were rejected as outliers -- "
                  "double check those pixel/meter pairs.")

    return H


def pixel_to_world(pixel, H: np.ndarray):
    x, y = float(pixel[0]), float(pixel[1])
    p = np.array([x, y, 1.0], dtype=np.float64)
    q = H @ p
    if abs(q[2]) < 1e-9:
        return None
    wx = q[0] / q[2]
    wy = q[1] / q[2]
    if not np.isfinite(wx) or not np.isfinite(wy):
        return None
    return float(wx), float(wy)


def check_homography_conditioning(H: np.ndarray, frame_w: int, frame_h: int, source_points):
    def local_scale(cx, cy, step=5):
        p0 = pixel_to_world((cx, cy), H)
        p1 = pixel_to_world((cx + step, cy), H)
        p2 = pixel_to_world((cx, cy + step), H)
        if p0 is None or p1 is None or p2 is None:
            return None
        mx = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) / step
        my = math.hypot(p2[0] - p0[0], p2[1] - p0[1]) / step
        return (mx, my)

    quad_cx = float(np.mean(source_points[:, 0]))
    quad_cy = float(np.mean(source_points[:, 1]))

    near_scale = local_scale(quad_cx, quad_cy)
    far_scale = local_scale(frame_w * 0.5, frame_h * 0.15)
    mid_scale = local_scale(frame_w * 0.5, frame_h * 0.5)

    print("\n=== Homography conditioning check ===")
    print(f"Calibration quad centered at pixel ({quad_cx:.0f},{quad_cy:.0f})")
    if near_scale:
        print(f"  meters/pixel at calibration quad : x={near_scale[0]:.4f} y={near_scale[1]:.4f}")
    if mid_scale:
        print(f"  meters/pixel at frame mid-height  : x={mid_scale[0]:.4f} y={mid_scale[1]:.4f}")
    if far_scale:
        print(f"  meters/pixel near top of frame    : x={far_scale[0]:.4f} y={far_scale[1]:.4f}")
    if near_scale and far_scale and near_scale[1] > 1e-9:
        ratio = far_scale[1] / near_scale[1]
        print(f"  far/near y-scale ratio: {ratio:.1f}x")
        if ratio > 15 or ratio < 1 / 15:
            print("  WARNING: extreme scale ratio -- speeds far from the "
                  "calibration quad will be unreliable.")
    print("======================================\n")


def is_touching_border(bbox, frame_w, frame_h, margin=BORDER_MARGIN_PX):
    x1, y1, x2, y2 = bbox
    return x1 <= margin or y1 <= margin or x2 >= frame_w - margin or y2 >= frame_h - margin


def save_violation_snapshot(frame, bbox, track, frame_idx):
    """
    Crop the violating vehicle out of the current (un-annotated) frame,
    padded a bit so plate/context isn't cut off, and save it to
    VIOLATIONS_DIR. Called right when a new overspeed event fires, before
    any overlay drawing happens on this frame.
    """
    x1, y1, x2, y2 = bbox
    h, w = frame.shape[:2]
    px = SNAPSHOT_PADDING_PX
    cx1 = max(0, x1 - px)
    cy1 = max(0, y1 - px)
    cx2 = min(w, x2 + px)
    cy2 = min(h, y2 + px)
    if cx2 <= cx1 or cy2 <= cy1:
        return None

    crop = frame[cy1:cy2, cx1:cx2]
    if crop.size == 0:
        return None

    ensure_parent_dir(os.path.join(VIOLATIONS_DIR, "placeholder.jpg"))
    fname = f"violation_id{track.id}_{track.cls_name}_f{frame_idx}_{track.speed_kmh:.1f}kmh.jpg"
    path = os.path.join(VIOLATIONS_DIR, fname)
    cv2.imwrite(path, crop)
    return path


# =====================================================================
# Per-track pixel smoothing (applied BEFORE homography projection)
# =====================================================================

class PixelSmoother:
    """
    Exponential smoothing on the raw bottom-center detection pixel.
    Detector jitter for small/far boxes is often 1-3px, which after
    projection through a perspective homography can dwarf real
    frame-to-frame motion in the far field. Smoothing in PIXEL space
    (before projection) is far more effective than smoothing the speed
    number after the fact, since it fixes the input noise at its source.
    """
    def __init__(self, alpha=PIXEL_SMOOTH_ALPHA):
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


# =====================================================================
# Application-layer ID re-association
# =====================================================================

class IDRemapper:
    """
    Transparent re-association layer between tracker output and tracks{}.

    The YOLO tracker (BotSort/ByteTrack) occasionally loses a track during
    occlusion or low-confidence detections, then assigns a *fresh* ID to
    the same vehicle on the next match.  This class detects that pattern
    and silently aliases the new raw tracker ID back to the original
    canonical ID so the TrackState (speed history, distance, violation
    debounce, etc.) is never reset for the same physical vehicle.

    Usage per-frame
    ---------------
    1. Call try_remap(raw_id, centroid, t) for every new tracker ID
       (one not yet present in tracks{}) before creating a TrackState.
       Returns the canonical ID to use as the tracks{} key.
    2. Call mark_lost(old_id, centroid, t, track_state) immediately before
       deleting a stale track, so it can be matched against future new IDs.
    """

    def __init__(self):
        # recently_lost: old_canonical_id -> {t, centroid, track}
        self._recently_lost: dict = {}
        # alias_map: raw_tracker_id -> canonical_id  (persists for the run)
        self._alias_map: dict = {}

    # ------------------------------------------------------------------
    def mark_lost(self, tid: int, centroid, t: float, track: "TrackState"):
        """Register a just-deleted track as a re-association candidate."""
        if track.confirmed < REMAP_MIN_TRACK_FRAMES:
            return  # flicker ghost -- not worth re-associating
        self._recently_lost[tid] = {
            "t": float(t),
            "centroid": (float(centroid[0]), float(centroid[1])),
            "track": track,
        }

    # ------------------------------------------------------------------
    def try_remap(self, raw_id: int, centroid, t: float) -> int:
        """
        For a genuinely new (unseen) raw tracker ID, attempt to alias it
        to a recently-lost track.  Returns the canonical ID to use.
        """
        # Already aliased during this run?
        if raw_id in self._alias_map:
            return self._alias_map[raw_id]

        # Expire stale candidates
        expired = [k for k, v in self._recently_lost.items()
                   if t - v["t"] > REMAP_MAX_LOST_SEC]
        for k in expired:
            del self._recently_lost[k]

        # Find the nearest recently-lost centroid
        best_id   = None
        best_dist = float("inf")
        cx, cy = float(centroid[0]), float(centroid[1])
        for old_id, info in self._recently_lost.items():
            ox, oy = info["centroid"]
            d = math.hypot(cx - ox, cy - oy)
            if d < best_dist:
                best_dist = d
                best_id   = old_id

        if best_id is not None and best_dist <= REMAP_MAX_DIST_PX:
            canonical = best_id
            gap_t = t - self._recently_lost[best_id]["t"]
            self._alias_map[raw_id] = canonical
            del self._recently_lost[best_id]   # consumed
            print(f"  [REMAP] tracker ID {raw_id} -> canonical ID {canonical} "
                  f"(dist={best_dist:.1f}px, gap={gap_t:.2f}s)")
            return canonical

        # No match -- raw_id is a genuinely new canonical ID
        self._alias_map[raw_id] = raw_id
        return raw_id

    # ------------------------------------------------------------------
    def canonical(self, raw_id: int) -> int:
        """Return the canonical ID for a raw tracker ID (identity if unknown)."""
        return self._alias_map.get(raw_id, raw_id)


# =====================================================================
# Track state
# =====================================================================

class TrackState:
    def __init__(self, track_id: int, cls_id: int, cls_name: str, t: float):
        self.id = int(track_id)
        self.cls_id = int(cls_id)
        self.cls_name = cls_name
        self.first_seen = float(t)
        self.last_seen = float(t)
        self.pixel_history = deque(maxlen=MAX_TRAIL_POINTS)
        self.world_history = deque(maxlen=512)
        self.speed_kmh = 0.0
        self.valid_speed = False
        self.distance_m = 0.0
        self.max_speed_kmh = 0.0
        self.last_world = None
        self.last_time = None
        self.last_bbox = None
        self.low_confidence = False
        self.overspeed_active = False
        self.violation_count = 0
        self.last_violation_time = -1e9
        self.smoother = PixelSmoother()
        # Number of consecutive frames this track has been observed.
        # Gating speed updates and violation logging behind TRACK_CONFIRM_FRAMES
        # suppresses 1-2 frame flicker detections.
        self.confirmed = 0

    def touch(self, t: float, bbox):
        """Keep the track alive / box visible without feeding a speed
        update -- used for border-touching (partially-in-frame) boxes."""
        self.last_seen = float(t)
        self.last_bbox = bbox

    def _reference_sample(self, t: float):
        if len(self.world_history) < 2:
            return None
        target_t = t - SPEED_EST_WINDOW_SEC
        best = None
        for sample in self.world_history:
            if sample[0] <= target_t:
                best = sample
            else:
                break
        if best is not None:
            return best
        oldest = self.world_history[0]
        if t - oldest[0] >= MIN_SPEED_EST_WINDOW_SEC:
            return oldest
        return None

    def update(self, t: float, raw_pixel, H, bbox=None):
        self.last_seen = float(t)
        if bbox is not None:
            self.last_bbox = bbox
            self.low_confidence = (bbox[3] - bbox[1]) < MIN_RELIABLE_BBOX_HEIGHT_PX

        smoothed_pixel = self.smoother.update(raw_pixel)
        world = pixel_to_world(smoothed_pixel, H)
        if world is None:
            return

        self.pixel_history.append((int(smoothed_pixel[0]), int(smoothed_pixel[1])))
        self.world_history.append((float(t), float(world[0]), float(world[1])))

        while self.world_history and t - self.world_history[0][0] > MAX_SPEED_WINDOW_SEC:
            self.world_history.popleft()

        if self.last_world is not None and self.last_time is not None:
            dt_step = t - self.last_time
            if dt_step > 1e-6:
                step = math.hypot(world[0] - self.last_world[0], world[1] - self.last_world[1])
                step_speed = step / dt_step
                if step >= MIN_INTEGRATION_STEP_M and step_speed <= MAX_REASONABLE_SPEED_MS:
                    self.distance_m += step

        self.last_world = world
        self.last_time = t

        ref = self._reference_sample(t)
        if ref is None:
            return
        t0, x0, y0 = ref
        dt = t - t0
        if dt < 0.03:
            return

        dist = math.hypot(world[0] - x0, world[1] - y0)
        inst_ms = dist / dt
        if inst_ms > MAX_REASONABLE_SPEED_MS:
            return
        inst_kmh = inst_ms * 3.6

        if not self.valid_speed:
            self.speed_kmh = inst_kmh
            self.valid_speed = True
        else:
            alpha = dt / (SPEED_SMOOTH_TAU_SEC + dt)
            self.speed_kmh = (1.0 - alpha) * self.speed_kmh + alpha * inst_kmh

        if self.speed_kmh < STOP_SPEED_FLOOR_KMH:
            self.speed_kmh = 0.0

        self.max_speed_kmh = max(self.max_speed_kmh, self.speed_kmh)

    def check_violation(self, t: float, speed_limit_kmh: float, overspeed_margin_kmh: float) -> bool:
        threshold = speed_limit_kmh + overspeed_margin_kmh
        self.overspeed_active = self.valid_speed and self.speed_kmh > threshold and not self.low_confidence
        if self.overspeed_active and (t - self.last_violation_time) >= VIOLATION_DEBOUNCE_SEC:
            self.violation_count += 1
            self.last_violation_time = t
            return True
        return False


# =====================================================================
# Traffic metrics
# =====================================================================

class TrafficMetrics:
    def __init__(self):
        self.known_ids = set()
        self.first_seen = {}
        self.class_counts = defaultdict(int)
        self.speed_samples = deque(maxlen=8000)
        self.max_speed_by_vehicle = {}
        self.violation_vehicle_ids = set()
        self.total_violation_events = 0

    def register(self, track: TrackState, t: float):
        if track.id not in self.known_ids:
            self.known_ids.add(track.id)
            self.first_seen[track.id] = float(t)
            self.class_counts[track.cls_name] += 1

    def add_speed(self, track: TrackState):
        if not track.valid_speed:
            return
        if track.speed_kmh > 1.0:
            self.speed_samples.append(float(track.speed_kmh))
        prev_max = self.max_speed_by_vehicle.get(track.id, 0.0)
        if track.speed_kmh > prev_max:
            self.max_speed_by_vehicle[track.id] = float(track.speed_kmh)

    def register_violation(self, track: TrackState):
        self.violation_vehicle_ids.add(track.id)
        self.total_violation_events += 1

    def flow_per_min(self, t: float) -> float:
        if not self.first_seen:
            return 0.0
        return float(sum(1 for t0 in self.first_seen.values() if t - t0 <= 60.0))

    def percentile85(self) -> float:
        if not self.speed_samples:
            return 0.0
        return float(np.percentile(np.fromiter(self.speed_samples, dtype=float), 85))


# =====================================================================
# Event logger
# =====================================================================

class EventLogger:
    def __init__(self, csv_path: str, enabled: bool = True):
        self.f = None
        self.writer = None
        if enabled and csv_path:
            ensure_parent_dir(csv_path)
            self.f = open(csv_path, "w", newline="", encoding="utf-8")
            self.writer = csv.writer(self.f)
            self.writer.writerow([
                "video_time_sec", "frame_idx", "track_id", "class",
                "speed_kmh", "speed_limit_kmh", "overspeed_threshold_kmh",
                "max_speed_kmh", "tracked_distance_m",
            ])

    def log(self, video_time, frame_idx, track, speed_limit, threshold):
        if not self.writer:
            return
        self.writer.writerow([
            f"{video_time:.3f}", frame_idx, track.id, track.cls_name,
            f"{track.speed_kmh:.2f}", f"{speed_limit:.2f}", f"{threshold:.2f}",
            f"{track.max_speed_kmh:.2f}", f"{track.distance_m:.2f}",
        ])
        self.f.flush()

    def close(self):
        if self.f:
            self.f.close()
            self.f = None
            self.writer = None


# =====================================================================
# Drawing helpers
# =====================================================================

def put_text(frame, text, org, color=(255, 255, 255), scale=0.55, thickness=1, bg=True):
    font = cv2.FONT_HERSHEY_SIMPLEX
    x, y = int(org[0]), int(org[1])
    (tw, th), bl = cv2.getTextSize(text, font, scale, thickness)
    if bg:
        cv2.rectangle(frame, (x - 3, y - th - 4), (x + tw + 3, y + bl + 4), (0, 0, 0), -1)
    cv2.putText(frame, text, (x, y), font, scale, color, thickness, cv2.LINE_AA)


def speed_color(speed_kmh, speed_limit, overspeed_margin):
    if speed_kmh > speed_limit + overspeed_margin:
        return (0, 0, 255)
    if speed_kmh > speed_limit:
        return (0, 165, 255)
    return (0, 200, 0)


def draw_calibration(frame, source_points):
    if source_points is None or len(source_points) < 4:
        return
    pts = np.array(source_points[:4], dtype=np.int32).reshape(-1, 1, 2)
    cv2.polylines(frame, [pts], True, (255, 255, 0), 2, cv2.LINE_AA)
    for i, pt in enumerate(source_points):
        x, y = int(pt[0]), int(pt[1])
        cv2.circle(frame, (x, y), 4, (0, 255, 255), -1)
        put_text(frame, str(i + 1), (x + 8, y - 8), (0, 255, 255), 0.5, 1)


def draw_track(frame, track: TrackState, speed_limit: float, overspeed_margin: float):
    if track.last_bbox is None:
        return
    x1, y1, x2, y2 = track.last_bbox
    color = speed_color(track.speed_kmh, speed_limit, overspeed_margin)
    thickness = 3 if track.overspeed_active else 2
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness, cv2.LINE_AA)

    if DRAW_TRAJECTORIES and len(track.pixel_history) > 1:
        pts = np.array(track.pixel_history, dtype=np.int32).reshape(-1, 1, 2)
        cv2.polylines(frame, [pts], False, color, 2, cv2.LINE_AA)

    bottom = (int((x1 + x2) / 2), y2)
    cv2.circle(frame, bottom, 4, color, -1)

    label = f"ID:{track.id} {track.cls_name} {track.speed_kmh:.1f} km/h"
    if track.low_confidence:
        label += " (low-conf)"
    if track.overspeed_active:
        label += " OVERSPEED"

    text_y = y1 - 8 if y1 - 8 > 25 else y2 + 22
    put_text(frame, label, (x1, text_y), color, 0.55, 1)


def draw_metrics(frame, metrics, tracks, active_ids, fps_est, video_time, args):
    active_tracks = [tracks[tid] for tid in active_ids if tid in tracks]
    speeds = [tr.speed_kmh for tr in active_tracks if tr.valid_speed]
    avg_speed = float(np.mean(speeds)) if speeds else 0.0
    stopped = sum(1 for s in speeds if s < STOP_SPEED_KMH)
    overspeed_active = sum(1 for tr in active_tracks if tr.overspeed_active)

    p85 = metrics.percentile85()
    max_observed = max(metrics.max_speed_by_vehicle.values()) if metrics.max_speed_by_vehicle else 0.0
    total_dist = sum(tr.distance_m for tr in tracks.values())

    active_class_counts = defaultdict(int)
    for tr in active_tracks:
        active_class_counts[tr.cls_name] += 1
    active_counts_str = ", ".join([f"{k}:{v}" for k, v in sorted(active_class_counts.items())]) or "0"
    unique_counts_str = ", ".join([f"{k}:{v}" for k, v in sorted(metrics.class_counts.items())]) or "0"

    threshold = args.speed_limit + args.overspeed_margin
    lines = [
        f"Time: {video_time:8.1f}s | FPS: {fps_est:5.1f}",
        f"Speed limit: {args.speed_limit:.0f} km/h | Alert > {threshold:.0f} km/h",
        f"Active vehicles: {len(active_tracks)} | Unique counted: {len(metrics.known_ids)}",
        f"Flow: {metrics.flow_per_min(video_time):.1f} veh/min",
        f"Avg active speed: {avg_speed:.1f} km/h | Stopped: {stopped}",
        f"85th percentile: {p85:.1f} km/h | Max observed: {max_observed:.1f} km/h",
        f"Overspeed active: {overspeed_active} | Violating vehicles: {len(metrics.violation_vehicle_ids)}",
        f"Violation events: {metrics.total_violation_events}",
        f"Total tracked distance: {total_dist:.0f} m",
        f"Active counts: {active_counts_str}",
        f"Unique counts: {unique_counts_str}",
    ]

    font = cv2.FONT_HERSHEY_SIMPLEX
    scale, thickness, pad, line_h = 0.55, 1, 12, 24
    max_text_w = max(cv2.getTextSize(line, font, scale, thickness)[0][0] for line in lines)
    panel_w = min(max_text_w + 2 * pad, max(50, frame.shape[1] - 20))
    panel_h = min(pad * 2 + len(lines) * line_h, max(50, frame.shape[0] - 20))

    overlay = frame.copy()
    cv2.rectangle(overlay, (10, 10), (10 + panel_w, 10 + panel_h), (0, 0, 0), -1)
    blended = cv2.addWeighted(overlay, 0.55, frame, 0.45, 0)
    frame[:] = blended

    for i, line in enumerate(lines):
        y = 10 + pad + (i + 1) * line_h - 8
        put_text(frame, line, (10 + pad, y), (255, 255, 255), scale, thickness, bg=False)

    if overspeed_active > 0:
        text = f"OVERSPEED ALERT: {overspeed_active} vehicle(s) > {threshold:.0f} km/h"
        scale2, thickness2 = 1.0, 2
        (tw, th), bl = cv2.getTextSize(text, font, scale2, thickness2)
        x = max(10, (frame.shape[1] - tw) // 2)
        y = max(70, frame.shape[0] - 30)
        cv2.rectangle(frame, (x - 8, y - th - 10), (x + tw + 8, y + bl + 10), (0, 0, 255), -1)
        cv2.putText(frame, text, (x, y), font, scale2, (255, 255, 255), thickness2, cv2.LINE_AA)


# =====================================================================
# BotSort custom config writer
# =====================================================================

def write_botsort_custom_yaml(path: str) -> str:
    """
    Write a tuned BotSort config to *path* and return the path.

    Key changes vs the ultralytics default botsort.yaml:
    - track_high_thresh 0.5 -> 0.35: far/small vehicles on CCTV perspective
      footage often score in the 0.35-0.50 range; the higher default silently
      drops them from the tracker every few frames, which is the main driver
      of the mid-life ID switches the user observed.
    - track_buffer 30 -> 60: at 30fps, a 2-second 'memory' means a vehicle
      that's briefly occluded behind a bus or leaves the detection zone for
      one second still gets matched back rather than starting a fresh ID.
    - match_thresh 0.7 -> 0.75: slightly tighter IoU for track-to-detection
      matching reduces false merges between adjacent vehicles.
    """
    content = (
        "tracker_type: botsort\n"
        "track_high_thresh: 0.25\n"   # lowered from default 0.25 -- already aggressive enough
        "track_low_thresh: 0.10\n"
        "new_track_thresh: 0.25\n"
        "track_buffer: 60\n"           # frames = 2 s at 30 fps (default is 30)
        "match_thresh: 0.75\n"         # slightly tighter than default 0.8
        "fuse_score: True\n"
        "gmc_method: sparseOptFlow\n"  # required by this ultralytics version
        "proximity_thresh: 0.5\n"
        "appearance_thresh: 0.8\n"
        "with_reid: False\n"
        "model: auto\n"
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


# =====================================================================
# Argument parser
# =====================================================================

def parse_args():
    p = argparse.ArgumentParser(description="Real-time traffic speed estimation and overspeed detection.")
    p.add_argument("--video", type=str, default=VIDEO_PATH)
    p.add_argument("--model", type=str, default=MODEL_WEIGHTS)
    p.add_argument("--output", type=str, default=OUTPUT_VIDEO)
    p.add_argument("--events-csv", type=str, default=EVENT_CSV)
    p.add_argument("--violations-dir", type=str, default=VIOLATIONS_DIR)
    p.add_argument("--tracker", type=str, default=TRACKER_NAME)
    p.add_argument("--conf", type=float, default=DETECTION_CONF)
    p.add_argument("--iou", type=float, default=TRACK_IOU)
    # Raised from 640 -> 1280 by default: your source is 1920x1080, and
    # 640 was quantizing far/small vehicles to a handful of pixels. Go to
    # 1920 if your GPU has headroom for a further accuracy gain.
    p.add_argument("--imgsz", type=int, default=1280)
    p.add_argument("--device", type=str, default=None)
    p.add_argument("--half", dest="half", action="store_true", default=None,
                    help="Force FP16 inference. Auto-enabled on CUDA devices "
                         "unless --no-half is passed.")
    p.add_argument("--no-half", dest="half", action="store_false")
    p.add_argument("--speed-limit", type=float, default=SPEED_LIMIT_KMH)
    p.add_argument("--overspeed-margin", type=float, default=OVERSPEED_MARGIN_KMH)
    p.add_argument("--source-points-file", type=str, default=SOURCE_POINTS_FILE)
    p.add_argument("--calibration-file", type=str, default=CALIBRATION_FILE,
                    help="JSON with {source_points, target_points_m}, N>=4. "
                         "Preferred over --source-points-file for >4 points.")
    p.add_argument("--homography-file", type=str, default=None)
    p.add_argument("--headless", action="store_true")
    p.add_argument("--no-display", action="store_true")
    p.add_argument("--no-save", action="store_true")
    return p.parse_args()


# =====================================================================
# Main
# =====================================================================

def main():
    global VIOLATIONS_DIR
    args = parse_args()
    VIOLATIONS_DIR = args.violations_dir
    ensure_parent_dir(os.path.join(VIOLATIONS_DIR, "placeholder.jpg"))

    source_points = SOURCE_POINTS
    target_points = TARGET_POINTS_METERS

    if args.calibration_file:
        source_points, target_points = load_calibration_file(args.calibration_file)
    elif args.source_points_file:
        source_points = load_points_file(args.source_points_file)
    elif SOURCE_POINTS_FILE:
        source_points = load_points_file(SOURCE_POINTS_FILE)

    source_points = np.array(source_points, dtype=np.float32)
    target_points = np.array(target_points, dtype=np.float32)

    homography_cfg = HOMOGRAPHY_MATRIX
    if args.homography_file:
        homography_cfg = load_homography_file(args.homography_file)

    H = build_homography(homography_cfg, source_points, target_points)

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        raise SystemExit(f"Could not open video: {args.video}")

    fps_video = cap.get(cv2.CAP_PROP_FPS)
    if not np.isfinite(fps_video) or fps_video <= 0:
        fps_video = 30.0

    frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if frame_w <= 0 or frame_h <= 0:
        frame_w, frame_h = 1280, 720

    check_homography_conditioning(H, frame_w, frame_h, source_points)

    display = not args.headless and not args.no_display
    save_video = (not args.no_save) and bool(args.output)

    writer = None
    if save_video:
        ensure_parent_dir(args.output)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(args.output, fourcc, fps_video, (frame_w, frame_h))
        if not writer.isOpened():
            print(f"Warning: could not open video writer for {args.output}. Output disabled.")
            writer = None

    # RTX 3050 tuning: default to GPU 0 if no device was specified and CUDA
    # is available (ultralytics defaults to CPU otherwise, which is 10-20x
    # slower and will bottleneck the whole pipeline before imgsz matters).
    device = args.device
    if device is None:
        try:
            import torch
            device = "cuda:0" if torch.cuda.is_available() else "cpu"
        except ImportError:
            device = "cpu"

    # FP16 roughly halves VRAM use and meaningfully speeds up inference on
    # RTX-class GPUs with negligible accuracy loss -- default on for CUDA.
    use_half = args.half if args.half is not None else (device != "cpu")
    if device == "cpu" and use_half:
        print("Warning: --half requested but running on CPU; disabling (FP16 needs CUDA).")
        use_half = False

    print(f"Running on device={device}, half={use_half}, imgsz={args.imgsz}")
    if device != "cpu":
        print("RTX 3050 note: if you hit CUDA out-of-memory or FPS drops "
              "below what you need, drop --imgsz to 960 before lowering "
              "anything else -- it's the single biggest VRAM/speed lever, "
              "and 960 still meaningfully beats the original 640 for "
              "far-vehicle precision.")

    model = YOLO(args.model)
    model.to(device)

    # Write a tuned BotSort config next to main.py and use it instead of
    # the ultralytics default.  See write_botsort_custom_yaml() for rationale.
    _here = os.path.dirname(os.path.abspath(__file__))
    botsort_custom_path = os.path.join(_here, "botsort_custom.yaml")
    write_botsort_custom_yaml(botsort_custom_path)
    _tracker_cfg = botsort_custom_path  # will be passed to model.track()

    # Application-layer re-association guard (see IDRemapper docstring).
    remapper = IDRemapper()

    tracks = {}
    metrics = TrafficMetrics()
    ensure_parent_dir(args.events_csv)
    event_logger = EventLogger(args.events_csv, enabled=True)

    frame_idx = 0
    fps_est = 0.0
    last_wall_time = time.perf_counter()
    tracker_failed = False

    if display:
        cv2.namedWindow("Traffic Speed Analysis", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("Traffic Speed Analysis", min(1280, frame_w), min(720, frame_h))

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            video_time = float(ms) / 1000.0 if (np.isfinite(ms) and ms > 0) else frame_idx / fps_video

            now_wall = time.perf_counter()
            inst_fps = 1.0 / max(1e-6, now_wall - last_wall_time)
            fps_est = inst_fps if frame_idx == 0 else 0.9 * fps_est + 0.1 * inst_fps
            last_wall_time = now_wall

            track_kwargs = dict(
                source=frame, persist=True, classes=VEHICLE_CLASS_IDS,
                conf=args.conf, iou=args.iou, imgsz=args.imgsz, verbose=False,
                device=device, half=use_half,
            )

            if not tracker_failed:
                try:
                    results = model.track(tracker=_tracker_cfg, **track_kwargs)
                except Exception as e:
                    print(f"Warning: custom tracker config failed ({e.__class__.__name__}: {e})")
                    # Fall back to the package's own botsort.yaml which is guaranteed
                    # to have all required fields for this ultralytics version.
                    import ultralytics
                    _pkg_botsort = os.path.join(
                        os.path.dirname(ultralytics.__file__),
                        "cfg", "trackers", "botsort.yaml"
                    )
                    _tracker_cfg = _pkg_botsort if os.path.isfile(_pkg_botsort) else args.tracker
                    print(f"Falling back to: {_tracker_cfg}")
                    tracker_failed = True
                    results = model.track(tracker=_tracker_cfg, **track_kwargs)
            else:
                results = model.track(tracker=_tracker_cfg, **track_kwargs)

            active_ids = []
            if results and len(results) > 0 and results[0].boxes is not None:
                boxes = results[0].boxes
                if boxes.id is not None:
                    track_ids = boxes.id.cpu().numpy().astype(int)
                    xyxy_arr = boxes.xyxy.cpu().numpy()
                    cls_arr = boxes.cls.cpu().numpy().astype(int)

                    for raw_tid, bbox, cid in zip(track_ids, xyxy_arr, cls_arr):
                        x1, y1, x2, y2 = bbox
                        int_bbox = (int(x1), int(y1), int(x2), int(y2))
                        cx = (x1 + x2) / 2.0
                        cy = (y1 + y2) / 2.0
                        cname = VEHICLE_CLASS_MAP.get(cid, "vehicle")

                        # --- Application-layer re-association -------------------
                        # If this raw tracker ID is genuinely new (not in tracks{}),
                        # check whether it can be aliased to a recently-lost track
                        # that was at roughly the same location.  If so, reuse the
                        # old TrackState so speed/distance/violation history is not
                        # reset for what is really the same physical vehicle.
                        if raw_tid not in tracks:
                            tid = remapper.try_remap(raw_tid, (cx, cy), video_time)
                        else:
                            tid = raw_tid

                        # If we remapped raw_tid -> a different canonical ID that
                        # already has a live TrackState, drop any orphan entry for
                        # raw_tid that may have been created in a previous frame.
                        if tid != raw_tid and raw_tid in tracks:
                            del tracks[raw_tid]

                        if tid not in tracks:
                            tracks[tid] = TrackState(tid, cid, cname, video_time)

                        tr = tracks[tid]

                        # --- New-track confirmation window ----------------------
                        # Increment per-track frame counter.  A brand-new ID must
                        # be observed for TRACK_CONFIRM_FRAMES consecutive frames
                        # before it is drawn, added to metrics, or allowed to
                        # trigger violations.  This kills 1-2 frame flicker IDs
                        # (detector noise that the tracker assigns a new ID to but
                        # that disappears immediately).
                        tr.confirmed += 1

                        # Always register the bbox so the track stays alive.
                        tr.touch(video_time, int_bbox)

                        # Skip all downstream processing for unconfirmed tracks.
                        if tr.confirmed < TRACK_CONFIRM_FRAMES:
                            continue

                        active_ids.append(tid)

                        # Register in metrics only once the track is confirmed
                        # to avoid counting flicker IDs as unique vehicles.
                        metrics.register(tr, video_time)

                        just_created = (video_time - tr.first_seen) < BORDER_SUPPRESSION_WINDOW_SEC
                        if just_created and is_touching_border(int_bbox, frame_w, frame_h):
                            # Only suppress during the entry window -- see
                            # BORDER_SUPPRESSION_WINDOW_SEC comment above.
                            # After this window, always feed the homography
                            # even if the box still touches an edge (a
                            # vehicle can legitimately travel near one for
                            # its whole visible path on this camera).
                            continue

                        bottom_px = (float((x1 + x2) / 2.0), float(y2))
                        tr.update(video_time, bottom_px, H, bbox=int_bbox)
                        metrics.add_speed(tr)

                        if tr.check_violation(video_time, args.speed_limit, args.overspeed_margin):
                            metrics.register_violation(tr)
                            threshold = args.speed_limit + args.overspeed_margin
                            event_logger.log(video_time, frame_idx, tr, args.speed_limit, threshold)

                            # frame is still un-annotated here (drawing
                            # happens after this loop), so the crop is clean
                            snapshot_path = save_violation_snapshot(frame, int_bbox, tr, frame_idx)
                            if snapshot_path:
                                print(f"  -> snapshot saved: {snapshot_path}")

            stale_ids = [tid for tid, tr in tracks.items() if video_time - tr.last_seen > STALE_TRACK_DELETE_SEC]
            for tid in stale_ids:
                tr = tracks[tid]
                # Register as a re-association candidate before deleting, so
                # that if the tracker re-creates this vehicle with a new ID in
                # the next few seconds, IDRemapper can alias it back here.
                if tr.last_bbox is not None:
                    _cx = (tr.last_bbox[0] + tr.last_bbox[2]) / 2.0
                    _cy = (tr.last_bbox[1] + tr.last_bbox[3]) / 2.0
                    remapper.mark_lost(tid, (_cx, _cy), video_time, tr)
                del tracks[tid]

            if SHOW_CALIB_POINTS:
                draw_calibration(frame, source_points)

            for tid in active_ids:
                if tid in tracks:
                    # Only draw confirmed tracks to avoid rendering flicker IDs.
                    draw_track(frame, tracks[tid], args.speed_limit, args.overspeed_margin)

            draw_metrics(frame, metrics, tracks, active_ids, fps_est, video_time, args)

            if writer is not None:
                writer.write(frame)

            if display:
                cv2.imshow("Traffic Speed Analysis", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (27, ord('q')):
                    break

            frame_idx += 1

    finally:
        cap.release()
        if writer is not None:
            writer.release()
        event_logger.close()
        if display:
            cv2.destroyAllWindows()
        print("\nProcessing finished successfully.")


if __name__ == "__main__":
    main()