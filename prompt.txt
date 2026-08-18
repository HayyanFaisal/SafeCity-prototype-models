# MASTER IMPLEMENTATION PROMPT FOR GEMINI 3.7 LLM
## System: SENTINEL — Traffic AI Command Center
### High-Performance Web Dashboard & Real-Time AI Inference Pipeline

---

## 1. MISSION OBJECTIVE

You are an expert full-stack AI engineer and systems architect. Your task is to build and wire a complete, production-grade, end-to-end web application named **SENTINEL — Traffic AI Command Center** for this repository.

The repository contains:
1. **Real-world trained AI models & inference scripts** in Python (YOLOv8, fast-plate-ocr, ByteTrack, BotSort, ConvNeXt, CLIP zero-shot).
2. **Stitch-generated UI templates & design assets** (located in `stitch_extracted/stitch_sentinel_traffic_ai_dashboard/` and `stitch_sentinel_traffic_ai_dashboard.zip`).
3. **Architectural specifications & design documents** (`DESIGN.md` and `Implementation.md`).

You must implement the complete full-stack solution:
- A high-performance **Python Backend** (`sentinel-ui/backend/server.py` + runner engines) supporting live threaded inference, video streaming (MJPEG/MP4), static asset serving (crops/evidence), REST APIs, WebSocket/SSE telemetry, and dynamic process management.
- A unified **Single Page Application (SPA)** (`sentinel-ui/frontend/`) integrating the Stitch UI design templates (TailwindCSS, dark glassmorphic design, Material Symbols icons, JetBrains Mono OCR typography, Chart.js / SVG telemetry charts, real-time tables, live video players, and toast notifications).
- Seamless, zero-lag **real-time analytics synchronization** across all 6 AI modules and the overview dashboard.

---

## 2. REPOSITORY AUDIT & RESOURCE MAPPING

### A. AI Modules & Directory Structure in Workspace
```
c:/UNI/FYP - Copy/
├── NumPlate/
│   └── anpr_project/
│       ├── detect_plate.py                 # ANPR detection & tracking engine (v6)
│       ├── license-plate-finetune-v1x.pt   # YOLO Plate detector checkpoint
│       ├── vehicle_vmmr_final.py           # Color (CLIP) + Make/Model (ConvNeXt)
│       ├── yolov8n.pt                      # Vehicle detection model
│       ├── models/make_model/fold1.pth     # ConvNeXt classifier (397 classes)
│       ├── models/color_model/             # Color model artifacts
│       ├── video.mp4, video_offset.mp4     # Input test videos
│       ├── output_annotated.mp4            # ANPR annotated inference video
│       ├── output_vmmr.mp4                 # VMMR annotated inference video
│       ├── cropped_plates/                 # Saved plate crop images (ID{id}_{text}.jpg)
│       ├── plate_log.csv, plate_summary.csv, plate_raw_reads.csv
│       └── vehicle_log.csv, vehicle_summary.csv
│
├── helmet_violation/
│   ├── run_inference.py                    # Helmet detection + ByteTrack + Re-ID
│   ├── helmet_model.pt                     # YOLO Helmet violation checkpoint
│   ├── custom_bytetrack.yaml               # Custom tracker config
│   ├── video(1).mp4                        # Input test video
│   ├── output_helmet_detection.mp4         # Annotated inference video
│   ├── violations_detected/                # Unique violator crops & full frames
│   │   ├── unique_violators/               # Crop: unique_violator_id{id}_f{frame}_conf{conf}.jpg
│   │   ├── full_frames/                    # Full frame: frame_{frame}_violator_id{id}.jpg
│   │   └── violator_crops/
│   ├── inference_report.json               # Full telemetry summary & violator array
│   └── violations_log.csv                  # Per-frame violation events
│
├── speed_estimation/
│   ├── main.py                             # Speed estimation + BotSort + Homography
│   ├── yolov8s.pt                          # YOLOv8s vehicle detection checkpoint
│   ├── botsort_custom.yaml, botsort.yaml   # BotSort tracker configs
│   ├── video(1).mp4, video.mp4             # Input test videos
│   ├── traffic_speed_output(1).mp4         # Annotated inference video
│   ├── overspeed_events.csv                # Overspeed violation events
│   └── violations/                         # Violation crops: violation_id{N}_{class}_f{frame}_{speed}kmh.jpg
│
├── accident_detection_model.pt/
│   ├── accident_input.mp4                  # Input accident test video
│   ├── accident_detection_model.pt.zip
│   └── best/
│       ├── data/
│       └── data.pkl, version
│
└── stitch_extracted/stitch_sentinel_traffic_ai_dashboard/
    ├── overview_dashboard/code.html        # Stitch UI Overview Template
    ├── anpr_module/code.html               # Stitch UI ANPR Template
    ├── speed_estimation/code.html          # Stitch UI Speed Estimation Template
    ├── overspeeding_anpr_module/code.html  # Stitch UI Overspeeding + ANPR Template
    ├── helmet_violation_module/code.html   # Stitch UI Helmet Violation Template
    ├── accident_detection_module/code.html # Stitch UI Accident Detection Template
    ├── vehicle_color_module/code.html      # Stitch UI Vehicle Color Template
    ├── stream_manager/code.html            # Stitch UI Stream Manager Template
    └── sentinel/DESIGN.md                  # Stitch Color Palette & Design Tokens
```

---

## 3. CORE ARCHITECTURAL SPECIFICATIONS

### A. Left Navigation Menu & Routes
The web application MUST feature a left sidebar with the following navigation items:
1. **Overview Dashboard** (`/` or `#overview`)
2. **ANPR** (`/anpr` or `#anpr`)
3. **Speed Estimation** (`/speed` or `#speed`)
4. **Overspeeding with ANPR** (`/overspeed` or `#overspeed`)
5. **Helmet Violation Detection with ANPR** (`/helmet` or `#helmet`)
6. **Accident Detection** (`/accident` or `#accident`)
7. **Vehicle Color Detection (ANPR + Specs)** (`/color` or `#color`)
8. **Stream Manager** (`/streams` or `#streams`) — upload video / live stream & select active models

### B. Module-Specific Feature Requirements

#### 1. ANPR Module (`#anpr`)
- **Live Video**: Show inference stream (from `output_annotated.mp4` or live engine) with bounding boxes, plate tags, and ROI zone dividers.
- **Real-Time KPIs**: Total Plates Confirmed, Active Tracks, Average OCR Confidence, Processing FPS.
- **Evidence Table (Live Updating)**:
  - Columns: Timestamp, Plate Crop Image (`cropped_plates/ID{id}_{text}.jpg`), Plate OCR Text (styled in `JetBrains Mono` with green/orange highlight for confirmed/provisional), OCR Confidence bar (%), Track ID badge (`#N`), Zone Pill (`main` / `right_boost`), Frame Number.
  - Hover / Click: Lightbox / modal showing high-res plate crop and raw candidate history.

#### 2. Speed Estimation Module (`#speed`)
- **Live Video**: Show inference stream (`traffic_speed_output(1).mp4` or live engine) with vehicle bounding boxes, speed tags, motion trails, and optional calibration quad.
- **Real-Time KPIs**: Active Tracked Vehicles, Average Speed (km/h), Max Speed Recorded, Total Overspeed Events, Speed Limit (8.0 km/h).
- **Live Speed Leaderboard Table**:
  - Track ID, Vehicle Class (Car / Motorcycle / Bus / Truck), Live Current Speed (km/h), Max Recorded Speed (km/h), Distance Traveled (m), Status (`OK` / `OVERSPEED` badge).
- **Speed Analytics**: Speed distribution chart (0-4, 4-8, 8-12, 12+ km/h).

#### 3. Overspeeding with ANPR Module (`#overspeed`)
- **Live Video**: Speed estimation stream with synchronized ANPR plate overlays.
- **Real-Time KPIs**: Overspeed Violations Count, Successfully Read Plates, Max Speed, Active Violators.
- **Violation Evidence Table (Crucial Requirement)**:
  - Tabular format showing:
    1. `#` (Index)
    2. `Timestamp` (Time in video / system clock)
    3. `Vehicle Crop Screenshot` (Image from `speed_estimation/violations/violation_id{id}_{class}_f{frame}_{speed}kmh.jpg`)
    4. `Plate Crop Screenshot` (Matched cropped license plate from ANPR `cropped_plates/`)
    5. `Plate OCR Result` (Extracted alphanumeric string in mono font)
    6. `Vehicle Class` (Car/Motorcycle icon & badge)
    7. `Measured Speed` (Red font, e.g., `12.04 km/h`)
    8. `Speed Limit` (`8.0 km/h`)
    9. `Overspeed Delta` (`+4.04 km/h` in orange/red badge)
    10. `Tracked Distance` (`10.97 m`)
    11. `Track ID` (`#33`)

#### 4. Helmet Violation Detection with ANPR (`#helmet`)
- **Live Video**: ByteTrack annotated stream (`output_helmet_detection.mp4` or live engine) showing green boxes (`With Helmet`) and crimson red boxes (`NO HELMET`) with motion trails and HUD overlay.
- **Real-Time KPIs**: Total Frames, Unique Bikers Tracked, Unique Helmet Violators, Compliance Rate (%), Filtered Pedestrian/Static Noise Count, Average FPS.
- **Violation Evidence Table (Crucial Requirement)**:
  - Tabular format showing:
    1. `Bike + Person Full Photo` (`violations_detected/full_frames/frame_{frame:04d}_violator_id{id:03d}.jpg`)
    2. `Cropped Violator ROI` (`violations_detected/unique_violators/unique_violator_id{id:03d}_f{frame:04d}_conf{conf}.jpg`)
    3. `Cropped Plate Screenshot` (Matched license plate crop from ANPR engine)
    4. `Plate OCR Text` (Extracted license plate string)
    5. `Rider Canonical ID` (`#canonical_id`)
    6. `Timestamp` (`MM:SS`)
    7. `Confidence Bar` (`98.2%` in red)
    8. `Frame #` (`#1604`)
    9. `Violation Badge` (`NO HELMET`)

#### 5. Vehicle Color Detection + Specs + ANPR (`#color`)
- **Live Video**: Vehicle VMMR inference stream (`output_vmmr.mp4` or live engine) showing color and make/model tags.
- **Real-Time KPIs**: Vehicles Classified, Most Common Color, Most Common Make/Brand, ANPR Match Rate (%).
- **Vehicle Intelligence Table**:
  - Columns: Vehicle Thumbnail, Plate Crop Screenshot, Plate OCR Text, Detected Color (Color Swatch Circle + Color Name), Detected Make/Model (e.g., Ford, Honda, Audi), Color Confidence bar (%), Brand Confidence bar (%), Timestamp, Track ID.
- **Analytics Charts**: Color breakdown horizontal bar chart (rendered with true color fills) and Brand distribution donut chart.

#### 6. Accident Detection Module (`#accident`)
- **Live Video**: Accident detection stream (`accident_output.mp4` or `accident_input.mp4` with live inference overlay).
- **Real-Time KPIs**: Accidents Detected, High Confidence Detections (>70%), Avg Confidence (%), FPS.
- **Accident Real-Time Feed**: Chronological card/feed stream showing timestamp, frame number, confidence gauge bar, severity level, and review button.

#### 7. Overview Dashboard (`#overview` or `#`)
- Aggregated real-time metrics across all active models.
- 6-card KPI strip: Active AI Modules, Total Plates Read, Helmet Violations, Overspeed Events, Accidents Flagged, System Processing FPS.
- 6-module Health Grid with live status pills (`RUNNING`, `IDLE`), live FPS gauges, last event time, and "Open Module →" shortcuts.
- Unified real-time activity feed streaming events from all modules.

#### 8. Stream Manager (`#streams`)
- **Input Source Selection**:
  - Drag-and-drop video file uploader (`.mp4`, `.avi`, `.mov`, `.mkv`, max 2GB) with instant progress bar.
  - RTSP stream URL input (`rtsp://username:password@ip:port/stream`).
  - Webcam / Video Device selector (`Device 0`, `Device 1`).
  - **Quick Launch Buttons** for repo pre-configured videos:
    - `NumPlate/anpr_project/video.mp4` (ANPR + Color)
    - `helmet_violation/video(1).mp4` (Helmet)
    - `speed_estimation/video(1).mp4` (Speed & Overspeed)
    - `accident_detection_model.pt/accident_input.mp4` (Accident)
- **AI Model Toggles**: Checkboxes to enable/disable specific models (`ANPR`, `Speed Estimation`, `Overspeeding + ANPR`, `Helmet Violation`, `Accident Detection`, `Vehicle Color Detection`).
- **Batch Action Controls**: `Start Selected Models`, `Stop All Models`, `Restart Pipeline`.

---

## 4. DESIGN SYSTEM & STITCH UI INTEGRATION

### A. Design Tokens & Theme
Follow the exact design tokens from `stitch_extracted/stitch_sentinel_traffic_ai_dashboard/sentinel/DESIGN.md`:
- **Surface / Background**: `#031425` (Deep space dark blue), `#070a0f`
- **Surface Container High / Card**: `#1b2b3c`, `#111622`
- **Surface Container Highest**: `#263648`
- **Primary / Brand Accent**: `#aec6ff`, `#508eff`, `#4f8dff`
- **Secondary / Violet**: `#d8b9ff`, `#a259ff`
- **Tertiary / Cyan**: `#44d8f1`, `#00bcd4`
- **Error / Red Violation**: `#ffb4ab`, `#ff3355`, `#93000a`
- **Success / Green Compliant**: `#00e676`
- **Warning / Orange Overspeed**: `#ff9f43`
- **Typography**: `Inter` for general UI & data tables; `JetBrains Mono` for all OCR plate strings, timestamps, and frame counters.

### B. Single Page Application (SPA) Assembly
Extract the inner contents of each Stitch `code.html` file and assemble them into a modular Single Page Application:
- `sentinel-ui/frontend/index.html`: Contains the persistent Topbar, persistent Left Sidebar, dynamic Main Content container (`<main id="main-content">`), and fixed Toast Notification container (`<div id="toast-container">`).
- `sentinel-ui/frontend/styles/`:
  - `tokens.css`: Core colors, fonts, spacing variables.
  - `custom.css`: Micro-animations, scrollbars, glassmorphic card effects, pulsing live badges.
- `sentinel-ui/frontend/scripts/`:
  - `app.js`: Route manager, sidebar toggle, clock, module switching.
  - `api.js`: Centralized REST & WebSocket API communication layer.
  - `modules/overview.js`: Overview dashboard rendering & real-time telemetry.
  - `modules/anpr.js`: ANPR player, live table, crop viewer modal.
  - `modules/speed.js`: Speed gauge, live leaderboard, speed distribution chart.
  - `modules/overspeed.js`: Combined overspeed + ANPR evidence table with dual crops.
  - `modules/helmet.js`: Helmet violation player, dual-crop violator evidence table.
  - `modules/accident.js`: Accident detection stream & event log.
  - `modules/color.js`: Vehicle intelligence table, color swatches, make/model charts.
  - `modules/streams.js`: Stream Manager, drag-drop uploader, module start/stop controls.
  - `utils.js`: Formatting, toast alert system, modal handlers.

---

## 5. BACKEND ENGINE & API SPECIFICATIONS (`server.py`)

Create a robust Python backend in `sentinel-ui/backend/server.py` using **Flask** or **FastAPI** with `Flask-CORS` / `CORSMiddleware`.

### Required API Endpoints:

#### 1. System & Telemetry APIs
- `GET /api/status`: Returns JSON status of all 6 modules (running state, processed frame count, FPS, total detections).
- `GET /ws/telemetry` or SSE `/api/stream/events`: Real-time streaming push of detection events.

#### 2. ANPR APIs
- `GET /api/anpr/plates`: Returns `plate_log.csv` records (reversed, newest first).
- `GET /api/anpr/summary`: Returns `plate_summary.csv` records.
- `GET /api/anpr/raw`: Returns `plate_raw_reads.csv` (paginated).
- `GET /crops/anpr/<path:filename>`: Serves plate images from `NumPlate/anpr_project/cropped_plates/`.
- `GET /video/anpr`: Serves `NumPlate/anpr_project/output_annotated.mp4` (with byte-range support).

#### 3. Speed & Overspeed APIs
- `GET /api/speed/events`: Returns `speed_estimation/overspeed_events.csv` parsed as JSON.
- `GET /api/speed/live`: Returns active in-memory tracked vehicles and their speeds.
- `GET /crops/speed/<path:filename>`: Serves overspeed vehicle crop images from `speed_estimation/violations/`.
- `GET /crops/speed/list`: Returns a JSON array of all saved overspeed crop filenames.
- `GET /video/speed`: Serves `speed_estimation/traffic_speed_output(1).mp4`.

#### 4. Helmet Violation APIs
- `GET /api/helmet/report`: Returns `helmet_violation/inference_report.json`.
- `GET /api/helmet/violations`: Returns `helmet_violation/violations_log.csv` parsed as JSON.
- `GET /crops/helmet/unique/<path:filename>`: Serves images from `helmet_violation/violations_detected/unique_violators/`.
- `GET /crops/helmet/fullframe/<path:filename>`: Serves images from `helmet_violation/violations_detected/full_frames/`.
- `GET /crops/helmet/crops/<path:filename>`: Serves images from `helmet_violation/violations_detected/violator_crops/`.
- `GET /video/helmet`: Serves `helmet_violation/output_helmet_detection.mp4`.

#### 5. Vehicle Color & Specs APIs
- `GET /api/color/vehicles`: Returns `NumPlate/anpr_project/vehicle_log.csv` parsed as JSON.
- `GET /api/color/summary`: Returns `NumPlate/anpr_project/vehicle_summary.csv`.
- `GET /video/color`: Serves `NumPlate/anpr_project/output_vmmr.mp4`.

#### 6. Accident Detection APIs
- `GET /api/accident/events`: Returns parsed accident events JSON from `accident_detection_model.pt/accident_events.json`.
- `GET /video/accident`: Serves `accident_detection_model.pt/accident_output.mp4` (or `accident_input.mp4`).

#### 7. Process Execution & Stream Management APIs
- `POST /api/module/start`: Body `{"module": "anpr" | "helmet" | "speed" | "color" | "accident"}`. Spawns background process with the exact model parameters.
- `POST /api/module/stop`: Body `{"module": "..."}`. Gracefully terminates the running process.
- `POST /api/stream/upload`: Handles multipart video file upload, saves to `sentinel-ui/uploads/`, and returns saved path.

---

## 6. STEP-BY-STEP IMPLEMENTATION INSTRUCTIONS

When executing this task, follow this exact workflow:

### Step 1: Create Directory Structure
Create the complete web application folder structure:
```
sentinel-ui/
├── backend/
│   ├── server.py
│   └── accident_runner.py
├── frontend/
│   ├── index.html
│   ├── styles/
│   │   ├── tokens.css
│   │   └── custom.css
│   └── scripts/
│       ├── app.js
│       ├── api.js
│       ├── utils.js
│       └── modules/
│           ├── overview.js
│           ├── anpr.js
│           ├── speed.js
│           ├── overspeed.js
│           ├── helmet.js
│           ├── accident.js
│           ├── color.js
│           └── streams.js
└── uploads/
```

### Step 2: Implement Backend (`server.py` & `accident_runner.py`)
1. Write `sentinel-ui/backend/accident_runner.py` to run YOLO inference on `accident_detection_model.pt/accident_input.mp4` and generate `accident_events.json` and `accident_output.mp4`.
2. Write `sentinel-ui/backend/server.py` with all static file handlers, CSV/JSON parsers, video streaming endpoints with byte-range headers, and subprocess process managers.
3. Ensure CORS is enabled for all routes.

### Step 3: Implement Frontend SPA Shell (`index.html`, `styles/`, `scripts/app.js`)
1. Assemble `sentinel-ui/frontend/index.html` with:
   - Google Fonts (`Inter`, `JetBrains Mono`).
   - TailwindCSS CDN with the exact color configuration from `sentinel/DESIGN.md`.
   - Material Symbols Outlined icons.
   - Persistent Topbar (Logo, Active Module Breadcrumb, Live Clock, GPU Status Pill).
   - Collapsible Left Navigation Bar with active state indicators and tooltips.
   - Dynamic main container (`#main-content`).
   - Toast container (`#toast-container`).
2. Write `sentinel-ui/frontend/scripts/app.js` with client-side routing, sidebar toggle, and timer lifecycle management (cleaning up polling timers on page change).

### Step 4: Implement All Module JavaScript Renderers
1. **Overview Dashboard** (`modules/overview.js`): Aggregate stats, live health pills, FPS indicators, and activity stream.
2. **ANPR Module** (`modules/anpr.js`): Video player, KPI cards, table with plate crops, JetBrains Mono OCR text, confidence bars, and track IDs.
3. **Speed Estimation** (`modules/speed.js`): Video player, speed leaderboard, overspeed events table, and speed distribution histogram.
4. **Overspeeding + ANPR** (`modules/overspeed.js`): Combined table merging `speed_estimation/overspeed_events.csv` with ANPR `cropped_plates/` and OCR text.
5. **Helmet Violation + ANPR** (`modules/helmet.js`): Dual-crop evidence table displaying bike full-frame photo, violator crop, ANPR plate crop, OCR string, confidence bar, and status badge.
6. **Vehicle Color Detection** (`modules/color.js`): Vehicle intelligence table with true color swatches, ConvNeXt make/model, confidence bars, and color distribution chart.
7. **Accident Detection** (`modules/accident.js`): Video player, accident severity KPIs, and chronological event feed.
8. **Stream Manager** (`modules/streams.js`): Quick-launch cards for repository video files, drag-and-drop video upload, RTSP input, and batch Start/Stop controls.

### Step 5: Implement Notification & Utility Helpers (`utils.js`, `api.js`)
1. Implement toast notifications for incoming violations.
2. Implement image modal / lightbox for viewing full-resolution evidence crops.
3. Implement violation watcher that alerts the user when new violations are recorded.

### Step 6: Verification & Validation
1. Verify all routes navigate smoothly without console errors.
2. Verify all CSV/JSON data endpoints return valid data from the workspace files.
3. Verify all video streams (`output_annotated.mp4`, `output_helmet_detection.mp4`, `traffic_speed_output(1).mp4`, `output_vmmr.mp4`, `accident_input.mp4`) play correctly in the UI.
4. Verify all crop image URLs resolve to the actual images saved on disk.
5. Verify Stream Manager upload and quick-launch handlers function as expected.

---

## 7. CRITICAL EXECUTION RULES

1. **Do NOT modify or break existing Python scripts in the base repository** (`NumPlate/`, `helmet_violation/`, `speed_estimation/`). The backend should read the outputs they generate or wrap them cleanly via subprocess commands.
2. **Preserve exact configurations**:
   - ANPR: `CONFIDENCE=0.25`, `OCR_CONF_THRESHOLD=0.40`, `RIGHT_ROI_FRACTION=0.25`.
   - Speed: `SPEED_LIMIT_KMH=8.0`, `TRACK_CONFIRM_FRAMES=4`, `PIXEL_SMOOTH_ALPHA=0.35`.
   - Helmet: `conf=0.25`, `violation_conf=0.38`, `min_displacement=18.0`, `reid_max_age=90`.
   - Color: CLIP 12 color classes + ConvNeXt 397 make/model classes.
3. **No Placeholders**: All tables, charts, video players, and image crops must be connected to real data files and endpoints.
4. **Rich Visual Aesthetics**: Maintain the Google Stitch dark surveillance command-center aesthetic — glassmorphic cards, vibrant accent glows (crimson red, emerald green, electric blue, violet), sleek progress bars, and crisp monospaced typography for all vehicle plates.

Proceed with the complete implementation now.
