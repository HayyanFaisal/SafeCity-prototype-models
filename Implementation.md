# SENTINEL — Implementation Guide
### Fully Functional Wiring Document
> Wire the Stitch-generated UI code to the existing Python AI modules in this repo.
> Run each Python module as-is (no changes to repo scripts), stand up the Flask backend, then connect the frontend.

---

## IMPORTANT: How to Use This File

1. Run each Python AI module locally (Phase 1) — **no changes to repo scripts**.
2. Stand up the Flask backend (Phase 2) that reads CSV/JSON outputs those scripts produce.
3. Wire the Stitch-generated HTML/CSS/JS to Flask endpoints (Phase 3+).
4. Each module page points its video player at the correct output `.mp4` file.
5. Tables auto-update by polling the Flask API every 2 seconds.

---

## Phase 0: Prerequisites

### Python dependencies for the backend server

```bash
pip install flask flask-cors watchdog pandas
```

Module-specific dependencies:

```bash
# ANPR
pip install ultralytics "fast-plate-ocr[onnx-gpu]" opencv-python torch scipy

# Helmet (uses existing custom_bytetrack.yaml)
pip install ultralytics opencv-python torch

# Speed Estimation
pip install ultralytics opencv-python torch

# Vehicle Color (CLIP + ConvNeXt)
pip install ultralytics torch timm torchvision transformers pillow scipy
```

### Directory structure

```
FYP - Copy/
├── NumPlate/anpr_project/           <- ANPR module
├── helmet_violation/                <- Helmet module
├── speed_estimation/                <- Speed + Overspeed module
├── accident_detection_model.pt/     <- Accident module
└── sentinel-ui/                     <- NEW: web app folder you create
    ├── backend/
    │   ├── server.py
    │   └── accident_runner.py
    └── frontend/
        ├── index.html
        ├── styles/
        └── scripts/
```

---

## Phase 1: Run the AI Modules (Zero Repo Changes)

### 1a. ANPR Module

```bash
cd "c:/UNI/FYP - Copy/NumPlate/anpr_project"
python detect_plate.py
```

Files produced (read by backend):
- `plate_log.csv` — timestamp, frame, track_id, plate_text, confidence, zone
- `plate_summary.csv` — one row per confirmed unique plate
- `plate_raw_reads.csv` — every OCR attempt
- `cropped_plates/ID{N}_{text}.jpg` — one crop per confirmed track
- `output_annotated.mp4` — annotated video (shown in UI)

### 1b. Vehicle Color + ANPR Module

```bash
cd "c:/UNI/FYP - Copy/NumPlate/anpr_project"
python vehicle_vmmr_final.py
```

Files produced:
- `vehicle_log.csv` — timestamp, frame, track_id, color, color_conf, brand, brand_conf
- `vehicle_summary.csv`
- `output_vmmr.mp4` — annotated video

### 1c. Helmet Violation Module

```bash
cd "c:/UNI/FYP - Copy/helmet_violation"
python run_inference.py ^
  --model helmet_model.pt ^
  --source "video(1).mp4" ^
  --output output_helmet_detection.mp4 ^
  --conf 0.25 ^
  --violation-conf 0.38 ^
  --tracker custom_bytetrack.yaml ^
  --min-displacement 18.0 ^
  --reid-max-age 90 ^
  --snapshot-dir violations_detected ^
  --crop-margin 25
```

Files produced:
- `inference_report.json` — total frames, violators, FPS, per-violator list
- `violations_log.csv` — every violation event per frame
- `violations_detected/unique_violators/` — best crop per unique violator
- `violations_detected/full_frames/` — annotated frame at violation moment
- `output_helmet_detection.mp4` — annotated video

### 1d. Speed Estimation Module

```bash
cd "c:/UNI/FYP - Copy/speed_estimation"
python main.py ^
  --source "video(1).mp4" ^
  --output "traffic_speed_output(1).mp4" ^
  --speed-limit 8.0 ^
  --overspeed-margin 0.0 ^
  --tracker botsort.yaml ^
  --conf 0.35 ^
  --imgsz 1280
```

Files produced:
- `overspeed_events.csv` — video_time_sec, frame_idx, track_id, class, speed_kmh, max_speed_kmh, tracked_distance_m
- `violations/*.jpg` — crop at overspeed: `violation_id{N}_{class}_f{frame}_{speed}kmh.jpg`
- `traffic_speed_output(1).mp4` — annotated video

### 1e. Accident Detection — Runner Script

Create `sentinel-ui/backend/accident_runner.py`:

```python
import cv2, json, os
from ultralytics import YOLO

MODEL = "c:/UNI/FYP - Copy/accident_detection_model.pt/best/weights/best.pt"
VIDEO = "c:/UNI/FYP - Copy/accident_detection_model.pt/accident_input.mp4"
OUT_V = "c:/UNI/FYP - Copy/accident_detection_model.pt/accident_output.mp4"
OUT_J = "c:/UNI/FYP - Copy/accident_detection_model.pt/accident_events.json"

model = YOLO(MODEL)
cap   = cv2.VideoCapture(VIDEO)
fps, w, h = cap.get(5), int(cap.get(3)), int(cap.get(4))
writer = cv2.VideoWriter(OUT_V, cv2.VideoWriter_fourcc(*'mp4v'), fps, (w,h))
events, idx = [], 0
while True:
    ret, frame = cap.read()
    if not ret: break
    res = model(frame, conf=0.25)
    writer.write(res[0].plot())
    for box in res[0].boxes:
        c = float(box.conf[0])
        if c > 0.25:
            events.append({"frame": idx, "timestamp_sec": round(idx/fps,2), "confidence": round(c,4)})
    idx += 1
cap.release(); writer.release()
json.dump(events, open(OUT_J,'w'), indent=2)
print(f"Done. {len(events)} accident events.")
```

---

## Phase 2: Flask Backend (server.py)

Create `sentinel-ui/backend/server.py`:

```python
from flask import Flask, jsonify, send_file, request
from flask_cors import CORS
import csv, json, os, subprocess

app  = Flask(__name__)
CORS(app)

ROOT = "c:/UNI/FYP - Copy"
ANPR = ROOT + "/NumPlate/anpr_project"
HELM = ROOT + "/helmet_violation"
SPD  = ROOT + "/speed_estimation"
ACC  = ROOT + "/accident_detection_model.pt"

def read_csv(p):
    if not os.path.exists(p): return []
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))

def read_json(p):
    if not os.path.exists(p): return {}
    with open(p, encoding='utf-8') as f: return json.load(f)

@app.route('/api/status')
def status():
    return jsonify({
        'anpr':     {'plates':    len(read_csv(ANPR+'/plate_summary.csv'))},
        'speed':    {'events':    len(read_csv(SPD+'/overspeed_events.csv'))},
        'helmet':   {'violators': read_json(HELM+'/inference_report.json').get('total_unique_helmet_violators', 0)},
        'color':    {'vehicles':  len(read_csv(ANPR+'/vehicle_log.csv'))},
        'accident': {'events':    len(read_json(ACC+'/accident_events.json') if os.path.exists(ACC+'/accident_events.json') else [])},
    })

# ANPR
@app.route('/api/anpr/plates')
def anpr_plates():
    rows = read_csv(ANPR+'/plate_log.csv'); rows.reverse(); return jsonify(rows)
@app.route('/api/anpr/summary')
def anpr_summary(): return jsonify(read_csv(ANPR+'/plate_summary.csv'))
@app.route('/crops/anpr/<path:fn>')
def anpr_crop(fn):
    p = ANPR+'/cropped_plates/'+fn
    return send_file(p) if os.path.exists(p) else ('', 404)
@app.route('/video/anpr')
def anpr_video(): return send_file(ANPR+'/output_annotated.mp4', mimetype='video/mp4')

# Speed
@app.route('/api/speed/events')
def speed_events(): return jsonify(read_csv(SPD+'/overspeed_events.csv'))
@app.route('/crops/speed/<path:fn>')
def speed_crop(fn):
    p = SPD+'/violations/'+fn
    return send_file(p) if os.path.exists(p) else ('', 404)
@app.route('/crops/speed/list')
def speed_crop_list():
    d = SPD+'/violations'
    return jsonify(os.listdir(d) if os.path.exists(d) else [])
@app.route('/video/speed')
def speed_video(): return send_file(SPD+'/traffic_speed_output(1).mp4', mimetype='video/mp4')

# Helmet
@app.route('/api/helmet/report')
def helmet_report(): return jsonify(read_json(HELM+'/inference_report.json'))
@app.route('/api/helmet/violations')
def helmet_violations():
    rows = read_csv(HELM+'/violations_log.csv'); rows.reverse(); return jsonify(rows)
@app.route('/crops/helmet/unique/<path:fn>')
def helmet_unique(fn):
    p = HELM+'/violations_detected/unique_violators/'+fn
    return send_file(p) if os.path.exists(p) else ('', 404)
@app.route('/crops/helmet/fullframe/<path:fn>')
def helmet_full(fn):
    p = HELM+'/violations_detected/full_frames/'+fn
    return send_file(p) if os.path.exists(p) else ('', 404)
@app.route('/video/helmet')
def helmet_video(): return send_file(HELM+'/output_helmet_detection.mp4', mimetype='video/mp4')

# Color
@app.route('/api/color/vehicles')
def color_vehicles():
    rows = read_csv(ANPR+'/vehicle_log.csv'); rows.reverse(); return jsonify(rows)
@app.route('/video/color')
def color_video(): return send_file(ANPR+'/output_vmmr.mp4', mimetype='video/mp4')

# Accident
@app.route('/api/accident/events')
def accident_events():
    p = ACC+'/accident_events.json'
    return jsonify(read_json(p) if os.path.exists(p) else [])
@app.route('/video/accident')
def accident_video():
    p = ACC+'/accident_output.mp4'
    if not os.path.exists(p): p = ACC+'/accident_input.mp4'
    return send_file(p, mimetype='video/mp4')

# Module control
procs = {}
CMDS = {
    'anpr':    {'cmd': ['python','detect_plate.py'],        'cwd': ANPR},
    'color':   {'cmd': ['python','vehicle_vmmr_final.py'],  'cwd': ANPR},
    'helmet':  {'cmd': ['python','run_inference.py','--model','helmet_model.pt',
                        '--source','video(1).mp4','--tracker','custom_bytetrack.yaml',
                        '--violation-conf','0.38','--reid-max-age','90',
                        '--snapshot-dir','violations_detected'], 'cwd': HELM},
    'speed':   {'cmd': ['python','main.py','--source','video(1).mp4','--speed-limit','8.0'], 'cwd': SPD},
    'accident':{'cmd': ['python', ROOT+'/sentinel-ui/backend/accident_runner.py'],  'cwd': ACC},
}

@app.route('/api/module/start', methods=['POST'])
def mod_start():
    m = request.get_json().get('module')
    if m not in CMDS: return jsonify({'error':'unknown'}), 400
    if m in procs and procs[m].poll() is None: return jsonify({'status':'already_running'})
    c = CMDS[m]; procs[m] = subprocess.Popen(c['cmd'], cwd=c['cwd'])
    return jsonify({'status':'started', 'pid': procs[m].pid})

@app.route('/api/module/stop', methods=['POST'])
def mod_stop():
    m = request.get_json().get('module')
    if m in procs and procs[m].poll() is None:
        procs[m].terminate(); return jsonify({'status':'stopped'})
    return jsonify({'status':'not_running'})

# File upload
UPLOAD = ROOT+'/sentinel-ui/uploads'
os.makedirs(UPLOAD, exist_ok=True)
@app.route('/api/stream/upload', methods=['POST'])
def upload():
    f = request.files.get('video')
    if not f: return jsonify({'error':'no file'}), 400
    p = os.path.join(UPLOAD, f.filename); f.save(p)
    return jsonify({'status':'uploaded', 'path': p})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
```

**Start:** `cd sentinel-ui/backend && python server.py`  
API at: `http://localhost:5000`

---

## Phase 3: Frontend JavaScript

### api.js

```javascript
const API = 'http://localhost:5000';
async function apiFetch(path) {
  try { const r = await fetch(API+path); return r.ok ? r.json() : null; }
  catch(e) { return null; }
}
function pollEndpoint(path, ms, cb) {
  const tick = async () => { const d = await apiFetch(path); if(d) cb(d); };
  tick(); return setInterval(tick, ms);
}
function imageUrl(path) { return API + path; }
function videoUrl(mod)  { return API + '/video/' + mod; }
function formatTime(iso) {
  if(!iso) return '--';
  return new Date(iso).toTimeString().slice(0,8);
}
```

### app.js (Router)

```javascript
const ROUTES = {
  '/':'/renderOverview', '/anpr':'renderANPR', '/speed':'renderSpeed',
  '/overspeed':'renderOverspeed', '/helmet':'renderHelmet',
  '/accident':'renderAccident', '/color':'renderColor', '/streams':'renderStreams'
};
let pollingTimers = {};

function navigate(route) {
  Object.values(pollingTimers).forEach(clearInterval);
  pollingTimers = {};
  document.querySelectorAll('[data-route]').forEach(el =>
    el.classList.toggle('active', el.dataset.route === route));
  const fn = ROUTES[route]; if(fn && window[fn]) window[fn]();
  document.getElementById('topbar-breadcrumb').textContent =
    'Home / ' + (route==='/' ? 'Overview' : route.slice(1));
}

document.querySelectorAll('[data-route]').forEach(el =>
  el.addEventListener('click', e => { e.preventDefault(); navigate(el.dataset.route); }));
document.getElementById('sidebar-toggle')?.addEventListener('click', () =>
  document.getElementById('sidebar').classList.toggle('collapsed'));
setInterval(() => {
  document.getElementById('topbar-clock').textContent = new Date().toTimeString().slice(0,8);
}, 1000);
navigate('/');
```

---

## Phase 4: Module Render Functions

### ANPR (anpr.js)

```javascript
function renderANPR() {
  document.getElementById('main-content').innerHTML = `
    <div class="kpi-strip" id="anpr-kpi"></div>
    <div class="split-view">
      <div class="video-card">
        <div class="video-header"><span class="badge-live">LIVE</span></div>
        <video controls loop><source src="${videoUrl('anpr')}" type="video/mp4"></video>
      </div>
      <div class="panel-card">
        <h3>Plate Detections</h3>
        <table class="evidence-table">
          <thead><tr><th>Time</th><th>Plate Crop</th><th>OCR Text</th><th>Conf</th><th>Track</th><th>Zone</th><th>Frame</th></tr></thead>
          <tbody id="anpr-tbody"></tbody>
        </table>
      </div>
    </div>`;

  pollingTimers['anpr'] = pollEndpoint('/api/anpr/plates', 2000, plates => {
    document.getElementById('anpr-tbody').innerHTML = plates.slice(0,100).map(p => {
      const conf = Math.round(parseFloat(p.confidence)*100);
      const ok   = conf >= 40;
      return `<tr class="${ok?'row-ok':'row-provisional'}">
        <td class="mono">${formatTime(p.timestamp)}</td>
        <td><img class="plate-thumb" src="${imageUrl('/crops/anpr/ID'+p.track_id+'_'+p.plate_text+'.jpg')}" onerror="this.style.display='none'"></td>
        <td><span class="plate-text ${ok?'confirmed':'provisional'}">${p.plate_text}</span></td>
        <td><div class="conf-bar"><div class="conf-fill" style="width:${conf}%"></div></div>${conf}%</td>
        <td><span class="badge-track">#${p.track_id}</span></td>
        <td><span class="badge-zone">${p.zone}</span></td>
        <td class="mono">${p.frame}</td>
      </tr>`;
    }).join('');
  });
  pollingTimers['anpr-kpi'] = pollEndpoint('/api/anpr/summary', 5000, s => {
    document.getElementById('anpr-kpi').innerHTML =
      `<div class="kpi-card kpi-cyan"><div class="kpi-label">PLATES CONFIRMED</div><div class="kpi-value">${s.length}</div></div>`;
  });
}
```

### Helmet (helmet.js)

```javascript
function renderHelmet() {
  document.getElementById('main-content').innerHTML = `
    <div class="kpi-strip" id="helmet-kpi"></div>
    <div class="split-view">
      <div class="video-card">
        <div class="video-header"><span class="badge-live">LIVE</span><span>ByteTrack | conf=0.38</span></div>
        <video controls loop><source src="${videoUrl('helmet')}" type="video/mp4"></video>
      </div>
      <div class="panel-card">
        <h3>Helmet Violation Evidence</h3>
        <table class="evidence-table">
          <thead><tr><th>Bike Photo</th><th>Violator Crop</th><th>Rider ID</th><th>Time</th><th>Conf</th><th>Frame</th><th>Status</th></tr></thead>
          <tbody id="helmet-tbody"></tbody>
        </table>
      </div>
    </div>`;

  pollingTimers['helmet'] = pollEndpoint('/api/helmet/report', 3000, report => {
    const comp = report.total_with_helmet_box_detections > 0
      ? Math.round(report.total_with_helmet_box_detections /
          (report.total_with_helmet_box_detections + report.total_without_helmet_box_detections) * 100) : 0;
    document.getElementById('helmet-kpi').innerHTML = `
      <div class="kpi-card kpi-red"><div class="kpi-label">VIOLATORS</div><div class="kpi-value">${report.total_unique_helmet_violators||0}</div></div>
      <div class="kpi-card kpi-blue"><div class="kpi-label">BIKERS TRACKED</div><div class="kpi-value">${report.total_unique_bikers_tracked||0}</div></div>
      <div class="kpi-card kpi-green"><div class="kpi-label">COMPLIANCE</div><div class="kpi-value">${comp}%</div></div>
      <div class="kpi-card"><div class="kpi-label">AVG FPS</div><div class="kpi-value">${report.average_fps||'--'}</div></div>`;

    if(!report.unique_violators) return;
    document.getElementById('helmet-tbody').innerHTML =
      report.unique_violators.sort((a,b)=>b.confidence-a.confidence).map(v => {
        const id3  = String(v.track_id).padStart(3,'0');
        const fr4  = String(v.best_frame).padStart(4,'0');
        const conf = Math.round(v.confidence*100);
        const mm   = String(Math.floor(v.timestamp_sec/60)).padStart(2,'0');
        const ss   = String(Math.floor(v.timestamp_sec%60)).padStart(2,'0');
        return `<tr class="evidence-row row-violation">
          <td><img class="frame-thumb" src="${imageUrl('/crops/helmet/fullframe/frame_'+fr4+'_violator_id'+id3+'.jpg')}" onerror="this.style.display='none'"></td>
          <td><img class="plate-thumb" src="${imageUrl('/crops/helmet/unique/unique_violator_id'+id3+'_f'+fr4+'_conf'+conf+'.jpg')}" onerror="this.style.display='none'"></td>
          <td><span class="badge-track">#${v.track_id}</span></td>
          <td class="mono">${mm}:${ss}</td>
          <td><div class="conf-bar"><div class="conf-fill red" style="width:${conf}%"></div></div>${conf}%</td>
          <td class="mono">${v.best_frame}</td>
          <td><span class="badge-violation">NO HELMET</span></td>
        </tr>`;
      }).join('');
  });
}
```

### Speed (speed.js)

```javascript
function renderSpeed() {
  document.getElementById('main-content').innerHTML = `
    <div class="kpi-strip" id="speed-kpi"></div>
    <div class="split-view">
      <div class="video-card">
        <div class="video-header"><span class="badge-live">LIVE</span><span>Limit: 8.0 km/h</span></div>
        <video controls loop><source src="${videoUrl('speed')}" type="video/mp4"></video>
      </div>
      <div class="panel-card">
        <h3>Overspeed Events</h3>
        <table class="evidence-table">
          <thead><tr><th>Time (s)</th><th>Track</th><th>Class</th><th>Speed</th><th>Max</th><th>Distance</th></tr></thead>
          <tbody id="speed-tbody"></tbody>
        </table>
      </div>
    </div>`;

  pollingTimers['speed'] = pollEndpoint('/api/speed/events', 2000, events => {
    document.getElementById('speed-tbody').innerHTML =
      [...events].reverse().slice(0,100).map(e => {
        const over = parseFloat(e.speed_kmh) > parseFloat(e.speed_limit_kmh);
        return `<tr class="${over?'row-violation':''}">
          <td class="mono">${e.video_time_sec}</td>
          <td><span class="badge-track">#${e.track_id}</span></td>
          <td>${e.class}</td>
          <td class="${over?'speed-red':'speed-green'}">${parseFloat(e.speed_kmh).toFixed(1)} km/h</td>
          <td>${parseFloat(e.max_speed_kmh).toFixed(1)} km/h</td>
          <td>${parseFloat(e.tracked_distance_m).toFixed(2)} m</td>
        </tr>`;
      }).join('');
  });
}
```

### Overspeed + ANPR (overspeed.js)

```javascript
function renderOverspeed() {
  document.getElementById('main-content').innerHTML = `
    <div class="kpi-strip" id="overspeed-kpi"></div>
    <div class="split-view vertical">
      <div class="video-card"><video controls loop><source src="${videoUrl('speed')}" type="video/mp4"></video></div>
      <div class="panel-card full-width">
        <h3>Overspeed + ANPR Evidence</h3>
        <table class="evidence-table">
          <thead><tr><th>#</th><th>Time</th><th>Vehicle Crop</th><th>Plate Crop</th><th>Plate Text</th><th>Class</th><th>Speed</th><th>Over By</th><th>Distance</th><th>Track</th></tr></thead>
          <tbody id="overspeed-tbody"></tbody>
        </table>
      </div>
    </div>`;

  async function load() {
    const [spd, plates] = await Promise.all([apiFetch('/api/speed/events'), apiFetch('/api/anpr/plates')]);
    if(!spd) return;
    const lookup = {};
    (plates||[]).forEach(p => { if(!lookup[p.track_id]) lookup[p.track_id]=p; });
    document.getElementById('overspeed-tbody').innerHTML =
      [...spd].reverse().slice(0,50).map((e,i) => {
        const speed = parseFloat(e.speed_kmh);
        const over  = (speed - parseFloat(e.speed_limit_kmh)).toFixed(1);
        const plate = lookup[e.track_id];
        const pc    = plate ? imageUrl('/crops/anpr/ID'+plate.track_id+'_'+plate.plate_text+'.jpg') : '';
        return `<tr class="evidence-row row-violation">
          <td>${i+1}</td>
          <td class="mono">${e.video_time_sec}s</td>
          <td><img class="plate-thumb" src="${imageUrl('/crops/speed/violation_id'+e.track_id+'_'+e.class+'_f'+e.frame_idx+'_'+speed.toFixed(1)+'kmh.jpg')}" onerror="this.style.display='none'"></td>
          <td>${pc?'<img class="plate-thumb" src="'+pc+'" onerror="this.style.display=\'none\'">':'--'}</td>
          <td><span class="plate-text confirmed">${plate?plate.plate_text:'--'}</span></td>
          <td>${e.class}</td>
          <td class="speed-red">${speed.toFixed(1)} km/h</td>
          <td class="speed-orange">+${over} km/h</td>
          <td>${parseFloat(e.tracked_distance_m).toFixed(2)} m</td>
          <td><span class="badge-track">#${e.track_id}</span></td>
        </tr>`;
      }).join('');
  }
  load(); pollingTimers['overspeed'] = setInterval(load, 3000);
}
```

### Vehicle Color (color.js)

```javascript
const COLOR_HEX = {
  black:'#111',blue:'#3b82f6',brown:'#92400e',green:'#16a34a',
  grey:'#6b7280',orange:'#f97316',pink:'#ec4899',purple:'#a855f7',
  red:'#ef4444',silver:'#9ca3af',white:'#f0f0f0',yellow:'#facc15'
};

function renderColor() {
  document.getElementById('main-content').innerHTML = `
    <div class="kpi-strip" id="color-kpi"></div>
    <div class="split-view">
      <div class="video-card">
        <div class="video-header"><span class="badge-live">LIVE</span><span>CLIP + ConvNeXt</span></div>
        <video controls loop><source src="${videoUrl('color')}" type="video/mp4"></video>
      </div>
      <div class="panel-card">
        <h3>Vehicle Intelligence</h3>
        <table class="evidence-table">
          <thead><tr><th>Track</th><th>Color</th><th>Brand</th><th>Color Conf</th><th>Brand Conf</th><th>Time</th></tr></thead>
          <tbody id="color-tbody"></tbody>
        </table>
      </div>
    </div>`;

  pollingTimers['color'] = pollEndpoint('/api/color/vehicles', 2000, vehicles => {
    document.getElementById('color-tbody').innerHTML = vehicles.slice(0,50).map(v => {
      const sw = COLOR_HEX[v.color]||'#888';
      const cc = Math.round(parseFloat(v.color_conf)*100);
      const bc = Math.round(parseFloat(v.brand_conf)*100);
      return `<tr class="evidence-row">
        <td><span class="badge-track">#${v.track_id}</span></td>
        <td><span class="color-swatch" style="background:${sw}"></span>${v.color}</td>
        <td>${v.brand||'--'}</td>
        <td><div class="conf-bar"><div class="conf-fill" style="width:${cc}%;background:${sw}"></div></div>${cc}%</td>
        <td><div class="conf-bar"><div class="conf-fill blue" style="width:${bc}%"></div></div>${bc}%</td>
        <td class="mono">${formatTime(v.timestamp)}</td>
      </tr>`;
    }).join('');
  });
}
```

### Accident (accident.js)

```javascript
function renderAccident() {
  document.getElementById('main-content').innerHTML = `
    <div class="kpi-strip" id="accident-kpi"></div>
    <div class="video-card full">
      <div class="video-header"><span class="badge-live">LIVE</span></div>
      <video controls loop><source src="${videoUrl('accident')}" type="video/mp4"></video>
    </div>
    <div class="panel-card" style="margin-top:16px">
      <h3>Accident Events</h3>
      <div id="accident-feed"></div>
    </div>`;

  pollingTimers['accident'] = pollEndpoint('/api/accident/events', 3000, events => {
    const arr = Array.isArray(events) ? events : [];
    document.getElementById('accident-kpi').innerHTML = `
      <div class="kpi-card kpi-red"><div class="kpi-label">DETECTED</div><div class="kpi-value">${arr.length}</div></div>
      <div class="kpi-card kpi-orange"><div class="kpi-label">HIGH CONF >70%</div><div class="kpi-value">${arr.filter(e=>e.confidence>0.7).length}</div></div>`;
    document.getElementById('accident-feed').innerHTML = [...arr].reverse().slice(0,20).map(e =>
      `<div class="feed-item">
        <span class="feed-badge">ACCIDENT</span>
        <span class="mono">Frame ${e.frame} | ${e.timestamp_sec}s</span>
        <div class="conf-bar"><div class="conf-fill red" style="width:${Math.round(e.confidence*100)}%"></div></div>
        <span class="conf-label">${Math.round(e.confidence*100)}%</span>
      </div>`).join('');
  });
}
```

### Stream Manager (streams.js)

```javascript
function renderStreams() {
  const VIDS = [
    {label:'ANPR + Vehicle Color', file:'NumPlate/anpr_project/video.mp4', mods:['anpr','color']},
    {label:'Helmet Violation', file:'helmet_violation/video(1).mp4', mods:['helmet']},
    {label:'Speed Estimation', file:'speed_estimation/video(1).mp4', mods:['speed','overspeed']},
    {label:'Accident Detection', file:'accident_detection_model.pt/accident_input.mp4', mods:['accident']}
  ];
  document.getElementById('main-content').innerHTML = `
    <div class="streams-layout">
      <div class="panel-card">
        <h3>Quick Launch (Repo Videos)</h3>
        <div class="quick-grid">${VIDS.map(v=>`<div class="quick-card">
          <div class="ql-label">${v.label}</div>
          <div class="ql-file mono">${v.file}</div>
          <div class="ql-modules">${v.mods.map(m=>'<span class="badge-module">'+m+'</span>').join('')}</div>
        </div>`).join('')}</div>
      </div>
      <div class="panel-card">
        <h3>Select AI Modules</h3>
        <div class="module-toggles">
          ${['anpr','speed','overspeed','helmet','accident','color'].map(m=>`
          <label class="toggle-row"><input type="checkbox" value="${m}" checked class="mod-check"> ${m.toUpperCase()}</label>`).join('')}
        </div>
        <button id="btn-start" class="btn-primary">Start Selected</button>
        <button id="btn-stop"  class="btn-danger">Stop All</button>
      </div>
      <div class="panel-card">
        <h3>Upload Video</h3>
        <div class="drop-zone" id="dz">
          Drop video file here or click to browse<br><small>mp4, avi, mov, mkv | Max 2GB</small>
          <input type="file" id="fi" accept="video/*" hidden>
        </div>
        <div id="up-status"></div>
      </div>
    </div>`;

  document.getElementById('btn-start').onclick = async () => {
    const sel = [...document.querySelectorAll('.mod-check:checked')].map(c=>c.value);
    for(const m of sel) await fetch('http://localhost:5000/api/module/start',
      {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:m})});
    showToast('Started: '+sel.join(', '),'success');
  };
  document.getElementById('btn-stop').onclick = async () => {
    for(const m of ['anpr','speed','helmet','accident','color']) await fetch('http://localhost:5000/api/module/stop',
      {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({module:m})});
    showToast('All modules stopped','warning');
  };
  const dz=document.getElementById('dz'), fi=document.getElementById('fi');
  dz.onclick=()=>fi.click();
  dz.ondragover=e=>{e.preventDefault();dz.classList.add('dragover');};
  dz.ondragleave=()=>dz.classList.remove('dragover');
  dz.ondrop=e=>{e.preventDefault();dz.classList.remove('dragover');if(e.dataTransfer.files[0])uploadVid(e.dataTransfer.files[0]);};
  fi.onchange=()=>{if(fi.files[0])uploadVid(fi.files[0]);};
}
async function uploadVid(file) {
  const s=document.getElementById('up-status'); s.textContent='Uploading '+file.name+'...';
  const fd=new FormData(); fd.append('video',file);
  const r=await fetch('http://localhost:5000/api/stream/upload',{method:'POST',body:fd});
  const d=await r.json(); s.textContent=d.status==='uploaded'?'Uploaded: '+d.path:'Upload failed';
}
```

---

## Phase 5: Toast Notifications (utils.js)

```javascript
function showToast(msg, type='info') {
  const c=document.getElementById('toast-container'), t=document.createElement('div');
  t.className='toast toast-'+type;
  t.innerHTML='<span class="toast-msg">'+msg+'</span>';
  c.appendChild(t);
  setTimeout(()=>t.classList.add('show'),10);
  setTimeout(()=>{t.classList.remove('show');setTimeout(()=>t.remove(),300);},4000);
}

function watchViolations() {
  let hCount=0, sCount=0;
  setInterval(async ()=>{
    const h=await apiFetch('/api/helmet/report');
    if(h && (h.total_unique_helmet_violators||0)>hCount) {
      showToast('Helmet violation #'+(h.total_unique_helmet_violators)+'!','violation');
      hCount=h.total_unique_helmet_violators;
    }
    const s=await apiFetch('/api/speed/events');
    if(s && s.length>sCount) {
      const e=s[s.length-1];
      showToast('Overspeed: '+e.class+' #'+e.track_id+' @ '+parseFloat(e.speed_kmh).toFixed(1)+' km/h','violation');
      sCount=s.length;
    }
  },3000);
}
```

---

## Phase 6: Required HTML IDs

| ID | Purpose |
|---|---|
| `topbar-clock` | Live clock |
| `topbar-breadcrumb` | Active module name |
| `sidebar` | Sidebar (gets `.collapsed`) |
| `sidebar-toggle` | Collapse button |
| `main-content` | Router target |
| `toast-container` | Fixed bottom-right toast area |
| `[data-route]` | Nav links (sidebar) |

---

## Phase 7: Required CSS Classes

| Class | Purpose |
|---|---|
| `.video-card` | Video player card |
| `.kpi-strip` | KPI row container |
| `.kpi-card`, `.kpi-red/.kpi-blue/.kpi-green/.kpi-cyan` | KPI cards |
| `.evidence-table` | Data table |
| `.evidence-row` | Table row |
| `.row-violation` | Red-border violation row |
| `.row-ok` | Green-border compliant row |
| `.row-provisional` | Orange-border provisional row |
| `.plate-text.confirmed` | Green mono OCR text |
| `.plate-text.provisional` | Orange mono OCR text |
| `.plate-thumb` | 80×40px plate crop |
| `.frame-thumb` | 120×80px full frame |
| `.color-swatch` | 12px colored circle |
| `.conf-bar` + `.conf-fill` | Confidence bar |
| `.conf-fill.red/.blue` | Colored fills |
| `.badge-track` | #N track badge |
| `.badge-violation` | Violation status badge |
| `.badge-live` | Pulsing live badge |
| `.badge-zone` | Zone type pill |
| `.badge-module` | Module chip |
| `.speed-red/.speed-green/.speed-orange` | Speed colored text |
| `.split-view` | Side-by-side layout |
| `.split-view.vertical` | Stacked layout |
| `.panel-card` | Right panel |
| `.mono` | Monospaced text |
| `.drop-zone`, `.drop-zone.dragover` | Upload area |
| `.btn-primary`, `.btn-danger` | Action buttons |
| `.module-toggles`, `.toggle-row` | Module checkboxes |
| `.quick-grid`, `.quick-card` | Quick launch grid |
| `.toast`, `.toast.show` | Toast notification |
| `.toast-violation/.toast-success/.toast-warning` | Toast types |
| `.sidebar.collapsed` | Collapsed sidebar |
| `[data-route].active` | Active nav item |
| `.feed-item`, `.feed-badge` | Accident event feed |

---

## Phase 8: File and Path Reference

| Module | Video Flask Endpoint | Source File |
|---|---|---|
| ANPR | `/video/anpr` | `NumPlate/anpr_project/output_annotated.mp4` |
| Speed | `/video/speed` | `speed_estimation/traffic_speed_output(1).mp4` |
| Overspeed | `/video/speed` | Same as speed |
| Helmet | `/video/helmet` | `helmet_violation/output_helmet_detection.mp4` |
| Color | `/video/color` | `NumPlate/anpr_project/output_vmmr.mp4` |
| Accident | `/video/accident` | `accident_detection_model.pt/accident_output.mp4` |

| Module | Crop URL Pattern |
|---|---|
| ANPR plates | `/crops/anpr/ID{track_id}_{plate_text}.jpg` |
| Speed violations | `/crops/speed/violation_id{N}_{class}_f{frame}_{speed}kmh.jpg` |
| Helmet unique | `/crops/helmet/unique/unique_violator_id{id:03d}_f{frame:04d}_conf{conf}.jpg` |
| Helmet full frames | `/crops/helmet/fullframe/frame_{frame:04d}_violator_id{id:03d}.jpg` |

---

## Phase 9: Full Stack Startup

```bash
# Terminal 1 - ANPR
cd "c:/UNI/FYP - Copy/NumPlate/anpr_project" && python detect_plate.py

# Terminal 2 - Helmet
cd "c:/UNI/FYP - Copy/helmet_violation"
python run_inference.py --model helmet_model.pt --source "video(1).mp4" --tracker custom_bytetrack.yaml --violation-conf 0.38

# Terminal 3 - Speed
cd "c:/UNI/FYP - Copy/speed_estimation" && python main.py --source "video(1).mp4" --speed-limit 8.0

# Terminal 4 - Vehicle Color
cd "c:/UNI/FYP - Copy/NumPlate/anpr_project" && python vehicle_vmmr_final.py

# Terminal 5 - Flask backend
cd "c:/UNI/FYP - Copy/sentinel-ui/backend" && python server.py

# Terminal 6 - Frontend (or just open index.html)
cd "c:/UNI/FYP - Copy/sentinel-ui/frontend" && python -m http.server 3000
# Open http://localhost:3000
```

---

## Phase 10: Stitch Integration Checklist

After pasting Stitch UI code:

- [ ] `id="main-content"` on main area
- [ ] `id="sidebar"` on sidebar, `id="sidebar-toggle"` on collapse button
- [ ] `id="topbar-clock"` and `id="topbar-breadcrumb"` in topbar
- [ ] `id="toast-container"` fixed bottom-right div
- [ ] `data-route="/"` etc. on all sidebar nav links
- [ ] Import scripts: `utils.js` → `api.js` → `app.js` → all module JS files
- [ ] Import all CSS files in `<head>`
- [ ] Flask backend running at `http://localhost:5000`
- [ ] Test each route navigates and loads correctly
- [ ] Video `<source src>` URLs resolve via Flask
- [ ] Crop image paths match actual output directories
- [ ] No CORS errors in browser console
- [ ] Start/Stop buttons in Stream Manager work
- [ ] Toasts fire on new violations
- [ ] Polling stops when navigating away from module
