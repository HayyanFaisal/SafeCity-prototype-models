# SENTINEL — Traffic AI Command Center
### UI/UX Design Specification
> **Google Stitch-Inspired Design System** · Dark glassmorphism · Real-time analytics · Modular AI inference

---

## 0. Design Philosophy

Sentinel is a **premium, dark-mode AI operations dashboard** for traffic enforcement. The aesthetic draws from **Google Stitch** component library — card-based layouts, crisp typography, fluid transitions — adapted into a full-screen surveillance command-center feel.

| Design Principle | Application |
|---|---|
| **Clarity first** | Every pixel shows data, not decoration |
| **Live-feedback loops** | Stats pulse/animate when updated in real-time |
| **Scannable hierarchy** | KPIs → inference video → tabular evidence → charts |
| **Module isolation** | Each AI module is a self-contained route/page |
| **Zero ambiguity** | Color semantics: RED=violation · GREEN=compliant · BLUE=tracking |

---

## 1. Color and Token System

```css
/* === SENTINEL DESIGN TOKENS === */
:root {
  /* Backgrounds */
  --bg-root:        #070a0f;
  --bg-sidebar:     #0b0f18;
  --bg-card:        #111622;
  --bg-card-hover:  #161d2e;
  --bg-glass:       rgba(17, 22, 34, 0.75);

  /* Brand Gradient */
  --brand-from:     #4f8dff;
  --brand-to:       #a259ff;
  --brand-gradient: linear-gradient(135deg, #4f8dff 0%, #a259ff 100%);

  /* Accent Semantics */
  --accent-red:     #ff3355;   /* Violations / Danger */
  --accent-orange:  #ff9f43;   /* Warnings / Overspeed */
  --accent-green:   #00e676;   /* Compliant / Safe */
  --accent-blue:    #4f8dff;   /* Tracking / Info */
  --accent-cyan:    #00bcd4;   /* Speed / ANPR */
  --accent-purple:  #a259ff;   /* Color detection / AI */
  --accent-yellow:  #ffd60a;   /* Helmet / Alert */

  /* Text */
  --text-primary:   #f0f4f8;
  --text-secondary: #8a9bb0;
  --text-muted:     #4a5568;
  --text-code:      #7ee8c8;

  /* Borders */
  --border-card:    rgba(79, 141, 255, 0.12);
  --border-glow:    rgba(79, 141, 255, 0.35);
  --border-red:     rgba(255, 51, 85, 0.35);
  --border-green:   rgba(0, 230, 118, 0.25);

  /* Typography */
  --font-ui:        'Inter', system-ui, sans-serif;
  --font-mono:      'JetBrains Mono', 'Fira Code', monospace;

  /* Sidebar */
  --sidebar-width:      260px;
  --sidebar-collapsed:  72px;

  /* Radii */
  --radius-sm:   8px;
  --radius-md:   12px;
  --radius-lg:   16px;

  /* Shadows */
  --shadow-card:  0 4px 24px rgba(0,0,0,0.4);
  --shadow-glow:  0 0 20px rgba(79, 141, 255, 0.25);
  --shadow-red:   0 0 20px rgba(255, 51, 85, 0.3);
}
```

---

## 2. Typography Scale

| Role | Font | Size | Weight |
|---|---|---|---|
| Page Title | Inter | 24px | 700 |
| Section Header | Inter | 16px | 600 |
| Card Label | Inter | 11px | 500 UPPERCASE |
| Card KPI Value | Inter | 32px | 700 |
| Body / Table | Inter | 13px | 400 |
| Plate OCR Text | JetBrains Mono | 15px | 700 |
| Code / Timestamps | JetBrains Mono | 12px | 400 |

Google Fonts imports:
```html
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
```

---

## 3. Application Layout

```
+----------------------------------------------------------------------+
|  TOPBAR  .  Sentinel Logo  .  Active Module  .  Clock  .  Status     |
+----------+-----------------------------------------------------------+
|          |  MAIN CONTENT AREA                                        |
|          |                                                           |
| LEFT     |  +-----------------------------------------------+       |
| SIDEBAR  |  | KPI ROW (real-time stats -- module specific)   |       |
| (260px)  |  +-----------------------------------------------+       |
|          |                                                           |
| [icon]   |  +---------------------------+  +------------------+     |
| label    |  |  LIVE INFERENCE VIDEO     |  |  MODULE PANEL    |     |
|          |  |  (annotated stream)       |  |  (table/gallery  |     |
| [icon]   |  |                           |  |   / charts)      |     |
| label    |  +---------------------------+  +------------------+     |
|          |                                                           |
| [icon]   |  +-----------------------------------------------+       |
| label    |  |  EVENTS / LOG TABLE  (scrollable, real-time)  |       |
|          |  +-----------------------------------------------+       |
| [icon]   |                                                           |
| label    |                                                           |
|          |                                                           |
| ------   |                                                           |
| Settings |                                                           |
+----------+-----------------------------------------------------------+
```

---

## 4. Top Navigation Bar

**Height:** 56px
**Background:** `var(--bg-sidebar)` + 1px bottom border

| Slot | Content |
|---|---|
| Left | Shield logo mark + SENTINEL wordmark in brand gradient |
| Center | Active module breadcrumb: `Home / ANPR` |
| Right | Live system clock · GPU indicator dot · Session badge |

Elements:
- **Logo:** SVG shield icon — gradient fill brand-from to brand-to
- **Live Clock:** HH:MM:SS in mono font, updates every second
- **GPU Indicator:** Pulsing green dot + `GPU: Active` text badge
- **System Status:** Badge pills: `CUDA` · `Models Loaded` · `Recording`

---

## 5. Left Sidebar Navigation

**Width:** 260px (collapsible to 72px on toggle)
**Background:** `var(--bg-sidebar)` with 1px right border

### Navigation Items (in order)

```
Home  Overview Dashboard         [route: /]
-----------------------------------------
Cam   ANPR                       [route: /anpr]
Speed Speed Estimation           [route: /speed]
Alert Overspeeding + ANPR        [route: /overspeed]
Helm  Helmet Violation + ANPR    [route: /helmet]
Boom  Accident Detection         [route: /accident]
Color Vehicle Color + ANPR       [route: /color]
-----------------------------------------
Feed  Stream Manager             [route: /streams]
-----------------------------------------
Gear  Settings                   [route: /settings]
```

### Item States

| State | Style |
|---|---|
| Default | Icon (24px) + label, `--text-secondary` |
| Hover | Soft blue highlight `rgba(79,141,255,0.08)`, icon brand-blue |
| Active | Left 3px gradient bar + bold label + background `rgba(79,141,255,0.13)` |
| Collapsed | Icon only, centered, tooltip on hover |

---

## 6. Overview Dashboard (/)

The global dashboard aggregates live data from **all running modules**.

### KPI Strip (top, 6 cards in a row)

| Card | Value | Color |
|---|---|---|
| Active AI Modules | count running | blue |
| Total Plates Read | cumulative | cyan |
| Helmet Violations | today count | red |
| Overspeed Events | today count | orange |
| Accidents Flagged | today count | red |
| Inference FPS | avg across modules | green |

### Module Health Grid

6 mini-cards (2 rows x 3 cols), each showing:
- Module name + icon
- Status badge: RUNNING / IDLE / ERROR
- Current FPS gauge
- Last event timestamp
- Open Module arrow link

### Live Activity Feed

Right-column scrolling feed of all events, color-coded by module:
```
[14:32:01] ANPR -- Plate AHD613 detected (Track #3)
[14:32:04] Helmet -- Violator ID #17 flagged (92% conf)
[14:32:07] Speed -- Car ID #33 @ 12.04 km/h (limit: 8)
```

---

## 7. ANPR Module (/anpr)

**Script:** `NumPlate/anpr_project/detect_plate.py`
**Models:** `license-plate-finetune-v1x.pt` (YOLO plate detector) + `cct-s-v2-global-model` (OCR)
**Config:**
- `CONFIDENCE = 0.25`
- `OCR_CONF_THRESHOLD = 0.40`
- `EARLY_STOP_CONF = 0.90`
- `OCR_INTERVAL_ACTIVE = 1`, `OCR_INTERVAL_CONFIRMED = 8`
- `RIGHT_ROI_FRACTION = 0.25`, `RIGHT_ROI_UPSCALE = 1.8`
- `TRACK_IOU_THRESHOLD = 0.3`, `TRACK_MAX_AGE = 30`
**Output files:** `plate_log.csv`, `plate_raw_reads.csv`, `plate_summary.csv`, `cropped_plates/`

### Layout: 2-column

**Left (60%):** Live Inference Video Player
- Annotated stream from `output_annotated.mp4` or live feed
- Green bounding boxes around confirmed plates
- Orange boxes for provisional plates
- Cyan zone line (right ROI fraction boundary at 75% width)
- Overlay HUD: `Processed: NNN | Active tracks: N`
- Controls: Play / Pause / Skip / Live toggle

**Right (40%):** Real-time Detections Panel

### ANPR KPI Cards (top of right panel)

| Metric | Source |
|---|---|
| Total Plates Confirmed | `plate_summary.csv` row count |
| Active Tracks | live count from script |
| Avg OCR Confidence | mean of `confidence` column in `plate_log.csv` |
| Processing FPS | from script stdout |

### Plate Detection Table (live-updating)

Scrollable table, newest entries on top:

| Column | Data |
|---|---|
| Timestamp | ISO timestamp from `plate_log.csv` |
| Plate Crop | Thumbnail from `cropped_plates/ID{id}_{text}.jpg` |
| Plate OCR | Mono-font plate text (green=confirmed, orange=provisional) |
| Confidence | Progress bar + percentage |
| Track ID | Badge #N |
| Zone | Pill: `main` / `right_boost` |
| Frame # | Frame number |

Row hover: Expand to show larger plate crop + raw OCR candidates list.

### Plate Summary Stats

Below table: bar chart of detection frequency over time (group by minute).

---

## 8. Speed Estimation Module (/speed)

**Script:** `speed_estimation/main.py`
**Model:** `yolov8s.pt`
**Tracker:** BotSort (`botsort.yaml`)
**Config:**
- `SPEED_LIMIT_KMH = 8.0`
- `VEHICLE_CLASS_MAP = {2: car, 3: motorcycle, 5: bus, 7: truck}`
- `DETECTION_CONF = 0.35`
- `SOURCE_POINTS` calibration quad (4-point homography)
- `TRACK_CONFIRM_FRAMES = 4`
- `PIXEL_SMOOTH_ALPHA = 0.35`

### Layout: 2-column

**Left (65%):** Live Inference Video
- Trajectory trails per track
- Color-coded boxes: RED=overspeeding / GREEN=compliant
- Speed gauge overlay: large speedometer dial (bottom-left)
- Calibration quad toggle button

**Right (35%):** Speed Analytics Panel

### Speed KPI Cards

| Metric | Value |
|---|---|
| Active Vehicles | live tracker count |
| Avg Speed (km/h) | rolling mean |
| Max Observed Speed | peak `max_speed_kmh` from `overspeed_events.csv` |
| Overspeed Events | `overspeed_events.csv` count |
| Speed Limit | 8.0 km/h |

### Live Speed Leaderboard Table

Real-time list, sorted by speed descending:

| Column | Data |
|---|---|
| Track ID | #N badge |
| Class | car / motorcycle |
| Current Speed | Animated number (km/h) |
| Max Speed | from `overspeed_events.csv` |
| Distance (m) | `tracked_distance_m` |
| Status | OVERSPEED / OK pill |

### Speed Distribution Chart

Histogram (bins: 0-4, 4-8, 8-12, 12+), updating every 5s.

### Overspeed Events Log

Table from `overspeed_events.csv`:
`video_time_sec` · `frame_idx` · `track_id` · `class` · `speed_kmh` · snapshot thumbnail

---

## 9. Overspeeding + ANPR Module (/overspeed)

**Integration:** Speed Estimation + ANPR plate detection
**Output:** Speed violation crops from `speed_estimation/violations/` + plate crops from `cropped_plates/`

### Layout: Full-width

### KPI Bar (top)

| Metric | Value |
|---|---|
| Overspeeding Vehicles | count from `overspeed_events.csv` |
| Plates Successfully Read | count matched with ANPR |
| Peak Speed Recorded | max `speed_kmh` |
| Active Violations | live count |

### Main: Split View

- **Top 60%:** Live inference video (speed module with ANPR plate overlay)
- **Bottom 40%:** Violation Evidence Table

### Violation Evidence Table (Primary UI)

One row per violation event:

| Column | Content |
|---|---|
| # | Row index |
| Timestamp | `video_time_sec` as clock time |
| Vehicle Crop | Thumbnail: `violations/violation_id{N}_{class}_f{frame}_{speed}kmh.jpg` |
| Plate Crop | From ANPR `cropped_plates/` matched by track_id |
| Plate Text | OCR result (mono font) |
| Class | car / motorcycle pill |
| Speed | Large red number + km/h |
| Limit | 8.0 km/h |
| Overspeed By | +N.N km/h in orange |
| Distance | N.NN m |
| Frame | #NNNN |
| Track ID | #N badge |

Row Actions: Expand → full-frame screenshot + Download evidence package

### Analytics Charts

- Violations per hour bar chart
- Vehicle type breakdown (car vs motorcycle) donut
- Speed distribution histogram

---

## 10. Helmet Violation + ANPR Module (/helmet)

**Script:** `helmet_violation/run_inference.py`
**Model:** `helmet_model.pt` (YOLO)
**Tracker:** ByteTrack (`custom_bytetrack.yaml`)
**Tracker Config:**
- `track_high_thresh: 0.35`
- `track_low_thresh: 0.10`
- `new_track_thresh: 0.40`
- `track_buffer: 90` (keeps lost tracks for 3.6s)
- `match_thresh: 0.75`
**Inference Config:**
- `--conf 0.25`
- `--violation-conf 0.38`
- `--min-displacement 18.0` (pixels, separates vehicles from pedestrians)
- `--reid-max-age 90` (frame buffer for Canonical Track Re-ID)
- `--crop-margin 25`
**Output:** `violations_log.csv`, `inference_report.json`, `violations_detected/unique_violators/`, `violations_detected/full_frames/`, `violations_detected/violator_crops/`

### Layout: 2-column

**Left (60%):** Live Inference Video
- ByteTrack annotated stream: `output_helmet_detection.mp4`
- Red corner-rect boxes: NO HELMET violations
- Green corner-rect boxes: With Helmet
- Motion trajectory polylines per canonical track
- HUD overlay: Frame / Unique Bikers / Violators / Filtered / FPS
- Violation confidence threshold: 38%

**Right (40%):** Violation Evidence Panel

### Helmet KPI Cards

| Metric | Source |
|---|---|
| Total Frames Processed | `inference_report.json: total_frames_processed` |
| Unique Bikers Tracked | `inference_report.json: total_unique_bikers_tracked` |
| Helmet Violators | `inference_report.json: total_unique_helmet_violators` |
| Compliance Rate | with_helmet / (with + without) x 100% |
| Pedestrian/Static Filtered | `inference_report.json: total_pedestrian_static_filtered` |
| Avg GPU Speed | `inference_report.json: average_fps` FPS |

### Violation Evidence Table

Each detected helmet violator gets one row:

| Column | Content |
|---|---|
| Bike + Person Photo | `violations_detected/full_frames/frame_{frame:04d}_violator_id{id:03d}.jpg` |
| Cropped Violator ROI | `violations_detected/unique_violators/unique_violator_id{id:03d}_f{frame:04d}_conf{conf}.jpg` |
| Plate Crop (ANPR) | Matching plate from `cropped_plates/` by temporal proximity |
| Plate OCR | ANPR result (if matched) |
| Rider ID | #canonical_id |
| Timestamp | `timestamp_sec` formatted as MM:SS |
| Confidence | Red progress bar + XX% |
| Frame # | `best_frame` |
| Status | NO HELMET badge (red) |

Sorting: Confidence descending
Pagination: 20 rows per page

### Quick Stats

- Violations per minute timeline chart
- Helmet compliance donut: With Helmet (green) vs Without (red)

---

## 11. Accident Detection Module (/accident)

**Model:** `accident_detection_model.pt` (YOLO-based, from `accident_detection_model.pt/best/`)
**Input:** `accident_detection_model.pt/accident_input.mp4`

### Layout: Single-focus

**Full-width Inference Video (70% height)**
- Detection boxes around accident events
- Confidence labels per detection
- Frame counter + FPS overlay

**Analytics Strip (30% height below video)**

### Accident KPI Cards

| Metric | Value |
|---|---|
| Accidents Detected | cumulative count |
| High Confidence Events | conf > 0.7 count |
| Avg Detection Confidence | % |

### Accident Events Feed

Live log:
```
[Frame 0427 | 00:14] Accident Detected -- Confidence: 87.3%
[Frame 0512 | 00:17] Accident Detected -- Confidence: 92.1%
```

Each entry: frame crop thumbnail + confidence bar + timestamp + Review button

---

## 12. Vehicle Color Detection + ANPR Module (/color)

**Script:** `NumPlate/anpr_project/vehicle_vmmr_final.py`
**Models:**
- `yolov8n.pt` (vehicle detector)
- `models/make_model/fold1.pth` (ConvNeXt Make/Model classifier — 397 classes)
- `openai/clip-vit-base-patch32` (CLIP zero-shot color — 12 color classes)
**ANPR integration:** `detect_plate.py` runs in parallel
**Output:** `vehicle_log.csv`, `vehicle_summary.csv`
**Color classes:** black, blue, brown, green, grey, orange, pink, purple, red, silver, white, yellow
**Box coloring:** Green if `color_conf > 0.2 AND model_conf > 0.4`, else orange
**Config:**
- `SKIP_FRAMES = 2`
- `CONFIDENCE = 0.25`
- `MIN_VEHICLE_HEIGHT = 40`
- `MIN_HITS_BEFORE_CLASSIFY = 10`

### Layout: 2-column

**Left (60%):** Live Inference Video from `output_vmmr.mp4`
- Green boxes: high-confidence classification
- Orange boxes: low-confidence classification
- Labels: [Color] [Brand] -- [PlateText]
- ANPR plate overlay when matched

**Right (40%):** Vehicle Intelligence Panel

### Vehicle KPI Cards

| Metric | Value |
|---|---|
| Vehicles Classified | `vehicle_log.csv` count |
| Most Common Color | from frequency of `color` column |
| Most Common Brand | from frequency of `brand` column |
| ANPR Match Rate | matched / total vehicles |

### Vehicle Intelligence Table

| Column | Content |
|---|---|
| Vehicle Crop | Best crop thumbnail |
| Plate Crop | ANPR matched plate image |
| Plate Text | OCR from `plate_log.csv` |
| Color | Color swatch circle + name |
| Brand / Make | from `vehicle_log.csv: brand` |
| Color Conf | Mini progress bar |
| Brand Conf | Mini progress bar |
| Timestamp | `vehicle_log.csv: timestamp` |
| Track ID | #N |

### Color Distribution Chart

Horizontal bar chart using actual colors as bar fills:
```
white  |||||||||||||||||| 45%
red    |||||||| 18%
black  |||| 10%
```

### Brand/Make Distribution

Donut chart of top 10 detected brands.

---

## 13. Stream Manager (/streams) -- Source Upload Tab

A dedicated tab for configuring which AI models to run and from which source.

### Source Configuration

Options:
- Upload Video File (drag and drop)
- RTSP / Camera URL: `rtsp://...`
- Webcam / Device ID selector
- Use Pre-configured Video (repo files)

### Pre-configured Repo Videos (Quick Launch)

| Video File | Module | Size |
|---|---|---|
| `NumPlate/anpr_project/video.mp4` | ANPR + Vehicle Color | ~147MB |
| `helmet_violation/video(1).mp4` | Helmet Detection | ~108MB |
| `speed_estimation/video(1).mp4` | Speed Estimation | ~108MB |
| `accident_detection_model.pt/accident_input.mp4` | Accident Detection | ~10MB |

### AI Module Toggles

Checkboxes to select active modules:
- ANPR Detection
- Speed Estimation
- Overspeeding + ANPR
- Helmet Violation + ANPR
- Accident Detection
- Vehicle Color + ANPR

Buttons: START SELECTED / STOP ALL

### Upload Area

Drag-and-drop zone:
- Supports: .mp4, .avi, .mov, .mkv
- Max size: 2GB
- After upload: assign to AI module(s) then Start inference

---

## 14. Component Library

### A. KPI Stat Card

Structure:
- Label (11px, uppercase, muted color)
- KPI value (32px, bold, color-coded)
- Trend indicator (up/down arrow + percentage)
- Mini sparkline chart (optional)

Style:
- Background: `var(--bg-card)`
- Border: 1px `var(--border-card)`
- Left accent bar: 3px, color based on metric type
- Hover: slight glow `var(--shadow-glow)`
- Value animates via number tween on update

### B. Live Inference Video Player

Structure:
- Status bar: [HD] [FPS: 24] [LIVE dot]
- Video/canvas element filling the card
- Control bar: Play / Pause / Skip / timestamp
- Action buttons: Screenshot / Download

### C. Evidence Table Row

Structure:
- Violation rows: left 3px red border
- Compliant rows: left 3px green border
- Columns: thumbnail + plate crop + OCR text + confidence bar + class pill + action buttons
- Hover: row highlight + action buttons appear
- Click: expand to show full-frame modal

### D. Badge Pills

Violation badge: dark red background, red text, red border
Live badge: dark green background, green text, pulsing animation
Confirmed badge: dark blue background, blue text
Zone pill: subtle background, secondary text color

### E. Plate OCR Display

- JetBrains Mono, 18px, green text (`--accent-green`)
- Dark background `rgba(0,0,0,0.6)`
- Border: 1px `var(--accent-green)`
- Border-radius: 6px
- Shows: plate text + confidence dot + percentage

### F. Status Indicators

- Running: green pulsing dot
- Idle: grey static dot
- Error: red blinking dot
- Loading: blue spinner

---

## 15. Micro-Animations and Interactions

| Interaction | Animation |
|---|---|
| New violation row | Slide-in from right + red flash fade |
| KPI value updates | Number counter tween, 400ms |
| Sidebar navigation | Smooth translate + fade, 200ms |
| Card hover | translateY(-2px) + shadow intensifies |
| Live badge | Pulsing opacity 0.6 to 1.0, 2s loop |
| GPU active dot | Ripple pulse with opacity fade |
| Video player loaded | Fade-in, 300ms |
| Modal open | Scale 0.9 to 1.0 + fade + backdrop blur |

---

## 16. Responsive Behavior

| Breakpoint | Layout Change |
|---|---|
| > 1440px | Full sidebar (260px) + 2-column content |
| 1024-1440px | Sidebar collapses to icons (72px) + 2-column |
| 768-1024px | Sidebar hidden (hamburger) + stacked columns |
| < 768px | Mobile: bottom tab bar + single column |

---

## 17. Google Stitch Design Elements Adopted

Minimal, best-fit elements from Google Stitch style:

| Stitch Element | Usage in Sentinel |
|---|---|
| Elevated card with 12px radius | All KPI cards, evidence cards |
| Muted dividers | Between sidebar sections, table rows |
| Icon-first navigation | Left sidebar with Material Symbols icons |
| Status chips/pills | Violation status, module status, OCR zone |
| Dense data table styling | Evidence tables across all modules |
| Consistent 8px grid spacing | All padding/margin in multiples of 8 |
| Focused empty state | When idle: centered icon + message |
| Toast notifications | Real-time violation alerts (bottom-right) |

Icons: Use Material Symbols (outlined style) -- part of Google design ecosystem.

---

## 18. Google Design System Component Mapping

| Our Component | Inspired By |
|---|---|
| KPI cards | Google Analytics cards |
| Dark theme tokens | Google Cloud Console dark mode |
| Table with action rows | Google Workspace table patterns |
| Badge chips | Material Design 3 chips |
| Left sidebar navigation | Google Admin Console sidebar |
| Evidence modal | Google Stitch panel/sheet |
| Drag-and-drop upload | Google Drive upload area |

---

## 19. File Structure for the Web App

```
sentinel-ui/
├── index.html
├── styles/
│   ├── tokens.css
│   ├── layout.css
│   ├── components.css
│   ├── modules/
│   │   ├── anpr.css
│   │   ├── speed.css
│   │   ├── helmet.css
│   │   ├── overspeed.css
│   │   ├── accident.css
│   │   └── color.css
│   └── animations.css
├── scripts/
│   ├── app.js
│   ├── api.js
│   ├── modules/
│   │   ├── anpr.js
│   │   ├── speed.js
│   │   ├── helmet.js
│   │   ├── overspeed.js
│   │   ├── accident.js
│   │   └── color.js
│   └── utils.js
├── assets/
│   ├── logo.svg
│   └── icons/
└── backend/
    ├── server.py
    ├── anpr_runner.py
    ├── speed_runner.py
    ├── helmet_runner.py
    ├── accident_runner.py
    └── color_runner.py
```

---

## 20. Backend API Design

The frontend polls a local Flask or FastAPI server wrapping the Python inference scripts.

### Endpoints

| Method | Path | Response |
|---|---|---|
| GET | `/api/status` | All modules status + FPS |
| GET | `/api/anpr/plates` | Latest plate detections from `plate_log.csv` |
| GET | `/api/anpr/summary` | `plate_summary.csv` |
| GET | `/api/speed/events` | `overspeed_events.csv` |
| GET | `/api/speed/live` | Active tracks + speeds |
| GET | `/api/helmet/report` | `inference_report.json` |
| GET | `/api/helmet/violations` | `violations_log.csv` |
| GET | `/api/color/vehicles` | `vehicle_log.csv` |
| GET | `/api/accident/events` | Accident detection log |
| POST | `/api/stream/upload` | Upload video file |
| POST | `/api/module/start` | Start a module |
| POST | `/api/module/stop` | Stop a module |
| GET | `/video/{module}` | MJPEG stream |
| GET | `/crops/{module}/{filename}` | Serve cropped images |

### Real-time Updates

- SSE (Server-Sent Events) or WebSocket at `/ws/events`
- Frontend subscribes for JSON events as they are detected
- Event format: `{ "module": "anpr", "type": "plate_detected", "data": {...} }`
- Polling interval: 2s for tables, 100ms for video frames

---

## 21. Data Contracts (from Existing Repo Files)

### ANPR Event (plate_log.csv)

```json
{
  "timestamp": "2026-08-14T00:23:06",
  "frame": 206,
  "track_id": 1,
  "plate_text": "CUS4005",
  "confidence": 0.800,
  "zone": "right_boost"
}
```

### Speed Event (overspeed_events.csv)

```json
{
  "video_time_sec": 13.4,
  "frame_idx": 335,
  "track_id": 33,
  "class": "car",
  "speed_kmh": 12.04,
  "speed_limit_kmh": 8.0,
  "overspeed_threshold_kmh": 8.0,
  "max_speed_kmh": 14.15,
  "tracked_distance_m": 10.97
}
```

### Helmet Violator (inference_report.json)

```json
{
  "track_id": 17,
  "best_frame": 1604,
  "timestamp_sec": 63.87,
  "confidence": 0.9820,
  "bbox": [412, 310, 698, 891],
  "crop_image": "unique_violators/unique_violator_id017_f1604_conf98.jpg"
}
```

### Vehicle Color (vehicle_log.csv)

```json
{
  "timestamp": "2026-08-15T05:09:00",
  "frame": 309,
  "track_id": 2,
  "color": "red",
  "color_conf": 0.757,
  "brand": "Ford",
  "brand_conf": 0.480
}
```

---

## 22. Design Checklist

- [ ] Dark background throughout (#070a0f root)
- [ ] Brand gradient on logo, active nav, KPI card left borders
- [ ] JetBrains Mono for all plate OCR text
- [ ] Color semantics consistent: red=violation, green=ok, blue=tracking
- [ ] Each module: live inference video + KPI strip + evidence table
- [ ] Helmet and Overspeed modules: bike photo + plate crop + OCR in table rows
- [ ] ANPR module: plate crop + OCR text + timestamp + confidence
- [ ] Stream Manager: file upload + quick-launch repo videos + module toggles
- [ ] Micro-animations on new data insertion
- [ ] Responsive at 1440px, 1024px, 768px breakpoints
- [ ] Material Symbols icons for all nav items
- [ ] Toast notifications for new violation events
- [ ] Screenshot/download buttons on evidence rows
- [ ] Empty states when modules are idle
