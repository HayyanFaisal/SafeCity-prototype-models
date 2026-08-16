import os
import sys
import torch

# Ensure User Site-Packages are discovered
for p in [
    os.path.expanduser(r'~\AppData\Roaming\Python\Python313\site-packages'),
    os.path.expanduser(r'~\AppData\Roaming\Python\Python312\site-packages'),
    os.path.expanduser(r'~\AppData\Roaming\Python\Python311\site-packages'),
]:
    if os.path.exists(p) and p not in sys.path:
        sys.path.insert(0, p)

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# Device Configuration (RTX 3050 CUDA / CPU fallback)
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
HALF_PRECISION = True if DEVICE == "cuda" else False

# Model Weights Paths
MODELS = {
    "plate_detector": os.path.join(BASE_DIR, "NumPlate", "anpr_project", "license-plate-finetune-v1x.pt"),
    "ocr_model_name": "cct-s-v2-global-model",
    "speed_detector": os.path.join(BASE_DIR, "speed_estimation", "yolov8s.pt"),
    "speed_tracker_yaml": os.path.join(BASE_DIR, "speed_estimation", "botsort_custom.yaml"),
    "helmet_detector": os.path.join(BASE_DIR, "helmet_violation", "helmet_model.pt"),
    "helmet_tracker_yaml": os.path.join(BASE_DIR, "helmet_violation", "custom_bytetrack.yaml"),
    "vmmr_make_model": os.path.join(BASE_DIR, "NumPlate", "anpr_project", "models", "make_model", "fold1.pth"),
    "accident_detector": os.path.join(BASE_DIR, "accident_model.pt"),
}

# Default Sample Videos
SAMPLE_VIDEOS = {
    "anpr": os.path.join(BASE_DIR, "NumPlate", "anpr_project", "video.mp4"),
    "speed": os.path.join(BASE_DIR, "speed_estimation", "video(1).mp4"),
    "helmet": os.path.join(BASE_DIR, "helmet_violation", "video(1).mp4"),
    "accident": os.path.join(BASE_DIR, "accident_detection_model.pt", "accident_input.mp4"),
}

# Uploads & Storage Directories
STORAGE_DIR = os.path.join(BASE_DIR, "backend_storage")
UPLOADS_DIR = os.path.join(STORAGE_DIR, "uploads")
CROPS_DIR = os.path.join(STORAGE_DIR, "crops")
VIOLATIONS_DIR = os.path.join(STORAGE_DIR, "violations")

for d in [STORAGE_DIR, UPLOADS_DIR, CROPS_DIR, VIOLATIONS_DIR]:
    os.makedirs(d, exist_ok=True)

# TextBee Webhook / SMS Gateway Configuration
TEXTBEE_CONFIG = {
    "api_key": os.getenv("TEXTBEE_API_KEY", "txb_Dj7PUPEIF5uIKjLEVrdw2t6uqTkqkHJF"),
    "device_id": os.getenv("TEXTBEE_DEVICE_ID", "6a815b593005599046591d4e"),
    "api_url": "https://api.textbee.dev/api/v1/gateway/devices/6a815b593005599046591d4e/send-sms",
    "default_recipient": "+923055541713",
    "enabled_by_default": True,
    "rules": {
        "accident": True,
        "overspeeding": True,
        "overspeed_margin_pct": 20, # alert only if speed > (limit + 20%)
        "helmet": True,
    }
}

# Default Speed Limit (km/h) - Configurable by Security Officer
DEFAULT_SPEED_LIMIT_KMH = 50.0

# Speed Homography Calibration
HOMOGRAPHY_SOURCE_POINTS = [
    [1121, 441],   # Far-left
    [1312, 433],   # Far-right
    [1459, 822],   # Near-right
    [1168, 824],   # Near-left
]
HOMOGRAPHY_TARGET_METERS = [
    [0.0, 4.50],
    [1.70, 4.50],
    [1.70, 0.0],
    [0.0, 0.0],
]
