# 🚦 SafeCity AI - Intelligent Traffic Management & Enforcement Suite (ITMS)

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![YOLOv8](https://img.shields.io/badge/YOLO-v8%20%7C%20v11-00FFFF.svg)](https://ultralytics.com)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An enterprise-grade, GPU-accelerated **Intelligent Traffic Management System (ITMS)** and AI Command Center. The platform unifies Computer Vision deep learning pipelines for multi-lane traffic surveillance, automated violation enforcement, and real-time security officer dispatch via SMS Webhooks.

---

## 🌟 Key Features & AI Modules

1. **🔤 Automatic Number Plate Recognition (ANPR)**:
   - YOLO license plate detection + `fast-plate-ocr` (`cct-s-v2-global-model`).
   - Image enhancement via Lanczos upscaling and CLAHE contrast equalization.
2. **⚡ Speed Estimation & Radar**:
   - Planar Homography coordinate mapping (pixels $\rightarrow$ real-world meters).
   - Sub-pixel trajectory smoothing and border noise suppression.
3. **🚨 Overspeed Enforcement + Integrated ANPR**:
   - **Interactive Manual Speed Limit Slider ($20\text{–}120\text{ km/h}$)**: Security officers can dynamically adjust corridor speed limits in real-time.
   - Automatically pairs speeding vehicles with their detected license plate crops.
4. **🪖 Helmet Violation + Integrated ANPR**:
   - Motorcyclist compliance tracking with ByteTrack and Canonical Re-ID.
   - Automatically pairs unhelmeted riders with their motorcycle license plate.
5. **🎨 Vehicle Description & Profiling (VMMR)**:
   - Zero-shot **OpenAI CLIP** vehicle color classification (12 color classes).
   - ConvNeXt & CarViT vehicle make/model recognition.
6. **💥 Emergency Accident & Hazard Detection**:
   - Real-time road traffic collision and crash detection with instant freeze-frame evidence capture.
7. **📲 TextBee SMS Webhook Alerts**:
   - Automated instant SMS dispatch to patrol officers (e.g. Jazz / Pakistani mobile networks) via TextBee Gateway.

---

## 🏗️ Architecture

```
├── backend/
│   ├── ai_engine/
│   │   ├── anpr.py               # License plate detector & fast-plate-ocr
│   │   ├── speed.py              # Homography speed estimation & sub-pixel smoothing
│   │   ├── helmet.py             # Helmet compliance & Canonical Re-ID tracker
│   │   ├── vmmr.py               # CLIP color & ConvNeXt make/model classifier
│   │   ├── accident.py           # Collision & hazard detector
│   │   └── unified_pipeline.py   # Multi-module orchestrator & cross-associator
│   ├── db/
│   │   └── mock_db.py            # Analytics engine & historical database
│   ├── services/
│   │   └── textbee_service.py    # TextBee SMS webhook gateway service
│   ├── config.py                 # System configuration & thresholds
│   └── app.py                    # FastAPI server & streaming endpoints
├── frontend/
│   ├── index.html                # Dark-mode Command Center UI
│   ├── app.js                    # Telemetry polling & chart renderers
│   └── styles.css                # Glassmorphism design tokens
├── requirements.txt              # Consolidated project dependencies
└── run_server.py                 # Main application entrypoint
```

---

## 🚀 Quick Start

### 1. Clone & Install Dependencies
```bash
git clone https://github.com/HayyanFaisal/SafeCity-prototype-models.git
cd SafeCity-prototype-models
pip install -r requirements.txt
```

*(Optional for NVIDIA GPU acceleration):*
```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
```

### 2. Start the Server
```bash
python run_server.py
```

### 3. Open Web Command Center
Open your browser and navigate to:
```
http://localhost:8000
```
