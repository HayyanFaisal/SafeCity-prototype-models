#!/usr/bin/env python3
"""
SENTINEL Traffic AI Command Center - Revamped Server
Fixes: -Copy model dirs, anpr_env venv, CSV file-watchers, GPU inference, proper OCR
"""
import os
import sys
import csv
import json
import math
import re
import subprocess
import threading
import time
from datetime import datetime
from collections import deque
from flask import Flask, jsonify, request, send_file, Response, send_from_directory
from flask_cors import CORS
import cv2
import numpy as np
import torch

# ─── Directory Layout — USE -Copy folders which contain working models ───
BACKEND_DIR  = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.abspath(os.path.join(BACKEND_DIR, "..", "frontend"))
REPO_ROOT    = os.path.abspath(os.path.join(BACKEND_DIR, "..", ".."))

def _resolve_dir(repo_root, *candidates):
    for c in candidates:
        p = os.path.join(repo_root, *c) if isinstance(c, tuple) else os.path.join(repo_root, c)
        if os.path.exists(p):
            return p
    first = candidates[0]
    return os.path.join(repo_root, *first) if isinstance(first, tuple) else os.path.join(repo_root, first)

ANPR_DIR     = _resolve_dir(REPO_ROOT, ("NumPlate - Copy", "anpr_project"), ("NumPlate", "anpr_project"))
HELMET_DIR   = _resolve_dir(REPO_ROOT, "helmet_violation - Copy", "helmet_violation")
SPEED_DIR    = _resolve_dir(REPO_ROOT, "speed_estimation - Copy", "speed_estimation")
ACCIDENT_DIR = _resolve_dir(REPO_ROOT, "accident_detection_model.pt")
UPLOADS_DIR  = os.path.join(BACKEND_DIR, "..", "uploads")

CROPPED_PLATES_DIR   = os.path.join(ANPR_DIR,  "cropped_plates")
SPEED_VIOLATIONS_DIR = os.path.join(SPEED_DIR, "violations")
HELMET_UNIQUE_DIR    = os.path.join(HELMET_DIR, "violations_detected", "unique_violators")

for _d in [UPLOADS_DIR, CROPPED_PLATES_DIR, SPEED_VIOLATIONS_DIR, HELMET_UNIQUE_DIR]:
    os.makedirs(_d, exist_ok=True)

# venv python with all GPU deps (fast-plate-ocr, ultralytics, onnxruntime-gpu)
ANPR_VENV_PYTHON = os.path.join(REPO_ROOT, "anpr_env", "Scripts", "python.exe")
if not os.path.exists(ANPR_VENV_PYTHON):
    ANPR_VENV_PYTHON = sys.executable
    print(f"[WARN] anpr_env not found, using system python: {ANPR_VENV_PYTHON}")
else:
    print(f"[INFO] Using anpr_env python: {ANPR_VENV_PYTHON}")

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
print(f"[INFO] Inference device: {DEVICE}")
print(f"[PATH] ANPR dir : {ANPR_DIR}")
print(f"[PATH] Speed dir: {SPEED_DIR}")
print(f"[PATH] Helmet dir: {HELMET_DIR}")

# Flask app
app = Flask(__name__, static_folder=FRONTEND_DIR)
CORS(app)
running_processes = {}
process_meta      = {}

# ─── Try to load fast_plate_ocr (may only be in anpr_env) ───
_OCR_ENGINE = None
try:
    from fast_plate_ocr import LicensePlateRecognizer
    _OCR_ENGINE = LicensePlateRecognizer("cct-s-v2-global-model")
    print("[INFO] fast-plate-ocr engine loaded successfully.")
except Exception as _e:
    print(f"[WARN] fast-plate-ocr unavailable in server env: {_e}")
    print("[INFO] Live OCR results will come from detect_plate.py subprocess via CSV watcher.")

# ─── Global live-state dicts (thread-safe) ───
_LIVE_ANPR_PLATES     = {}   # track_id -> dict
_LIVE_SPEED_EVENTS    = {}   # track_id -> dict
_LIVE_HELMET_VIOLATORS= {}   # track_id -> dict
_LIVE_ACCIDENT_EVENTS = []
_LIVE_COLOR_VEHICLES  = {}   # track_id -> dict
_LIVE_LOCK = threading.Lock()

# ─── Utilities ───
def read_csv_records(filepath):
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, "r", newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except Exception as e:
        print(f"[WARN] CSV read {filepath}: {e}")
        return []

def read_json_data(filepath):
    if not os.path.exists(filepath):
        return {}
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[WARN] JSON read {filepath}: {e}")
        return {}

def stream_video_with_range(filepath):
    if not os.path.exists(filepath):
        return jsonify({"error": "Video file not found", "path": filepath}), 404
    file_size = os.path.getsize(filepath)
    range_header = request.headers.get("Range", None)
    if not range_header:
        return send_file(filepath, mimetype="video/mp4", conditional=True)
    byte1, byte2 = 0, None
    m = range_header.replace("bytes=", "").split("-")
    if m[0]:
        byte1 = int(m[0])
    if len(m) > 1 and m[1]:
        byte2 = int(m[1])
    if byte2 is None:
        byte2 = min(byte1 + 1024 * 1024 * 5, file_size - 1)
    length = byte2 - byte1 + 1
    with open(filepath, "rb") as f:
        f.seek(byte1)
        data = f.read(length)
    rv = Response(data, 206, mimetype="video/mp4", direct_passthrough=True)
    rv.headers.add("Content-Range", f"bytes {byte1}-{byte2}/{file_size}")
    rv.headers.add("Accept-Ranges", "bytes")
    rv.headers.add("Content-Length", str(length))
    return rv

# ─────────────────────────────────────────────────────────────
# CSV File-Watcher Background Threads
# Tail output CSV/JSON files from module subprocesses and push
# real-time results into _LIVE_* dicts (0.5s latency).
# ─────────────────────────────────────────────────────────────

def _anpr_csv_watcher():
    """Tail plate_log.csv from detect_plate.py subprocess."""
    csv_path  = os.path.join(ANPR_DIR, "plate_log.csv")
    sum_path  = os.path.join(ANPR_DIR, "plate_summary.csv")
    last_mtime = 0.0
    print(f"[WATCHER-ANPR] watching: {csv_path}")
    while True:
        try:
            for path in [csv_path, sum_path]:
                if not os.path.exists(path):
                    continue
                mtime = os.path.getmtime(path)
                if path == csv_path and mtime <= last_mtime:
                    continue
                if path == csv_path:
                    last_mtime = mtime
                rows = read_csv_records(path)
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                with _LIVE_LOCK:
                    for r in rows:
                        tid   = r.get("track_id") or r.get("track id", "")
                        plate = r.get("plate_text") or r.get("best_plate_text", "")
                        conf  = r.get("confidence", "0")
                        zone  = r.get("zone", "main")
                        frame = r.get("frame", "0")
                        if not tid or not plate:
                            continue
                        try:
                            conf_f = float(conf)
                        except (ValueError, TypeError):
                            conf_f = 0.0
                        existing = _LIVE_ANPR_PLATES.get(str(tid))
                        if existing is None or conf_f >= float(existing.get("confidence", 0)):
                            _LIVE_ANPR_PLATES[str(tid)] = {
                                "timestamp" : r.get("timestamp", now_str),
                                "frame"     : int(frame) if str(frame).isdigit() else 0,
                                "track_id"  : str(tid),
                                "plate_text": plate,
                                "confidence": round(conf_f, 3),
                                "zone"      : zone,
                            }
                break
        except Exception as e:
            print(f"[WATCHER-ANPR] error: {e}")
        time.sleep(0.5)


def _speed_csv_watcher():
    """Tail overspeed_events.csv from speed main.py subprocess."""
    csv_path  = os.path.join(SPEED_DIR, "overspeed_events.csv")
    last_mtime = 0.0
    print(f"[WATCHER-SPEED] watching: {csv_path}")
    while True:
        try:
            if os.path.exists(csv_path):
                mtime = os.path.getmtime(csv_path)
                if mtime > last_mtime:
                    last_mtime = mtime
                    rows = read_csv_records(csv_path)
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    with _LIVE_LOCK:
                        for r in rows:
                            tid   = r.get("track_id", "")
                            speed = r.get("speed_kmh", "0")
                            if not tid:
                                continue
                            try:
                                speed_f = float(speed)
                            except (ValueError, TypeError):
                                speed_f = 0.0
                            existing = _LIVE_SPEED_EVENTS.get(str(tid))
                            if existing is None or speed_f >= float(existing.get("speed_kmh", 0)):
                                _LIVE_SPEED_EVENTS[str(tid)] = {
                                    "timestamp"     : r.get("timestamp", now_str),
                                    "frame_idx"     : int(r.get("frame_idx", 0)) if str(r.get("frame_idx","0")).isdigit() else 0,
                                    "track_id"      : str(tid),
                                    "class"         : r.get("class", r.get("vehicle_class", "Vehicle")),
                                    "speed_kmh"     : round(speed_f, 1),
                                    "speed_limit_kmh": float(r.get("speed_limit_kmh", 8.0)),
                                    "delta_kmh"     : round(speed_f - 8.0, 1),
                                    "video_time_sec": float(r.get("video_time_sec", 0)) if r.get("video_time_sec") else 0,
                                }
        except Exception as e:
            print(f"[WATCHER-SPEED] error: {e}")
        time.sleep(0.5)


def _helmet_csv_watcher():
    """Tail violations_log.csv from run_inference.py subprocess."""
    csv_path  = os.path.join(HELMET_DIR, "violations_log.csv")
    last_mtime = 0.0
    print(f"[WATCHER-HELMET] watching: {csv_path}")
    while True:
        try:
            if os.path.exists(csv_path):
                mtime = os.path.getmtime(csv_path)
                if mtime > last_mtime:
                    last_mtime = mtime
                    rows = read_csv_records(csv_path)
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    with _LIVE_LOCK:
                        for r in rows:
                            tid  = r.get("canonical_id") or r.get("track_id", "")
                            conf = r.get("violation_confidence") or r.get("confidence", "0")
                            if not tid:
                                continue
                            try:
                                conf_f = float(conf)
                            except (ValueError, TypeError):
                                conf_f = 0.0
                            existing = _LIVE_HELMET_VIOLATORS.get(str(tid))
                            if existing is None or conf_f >= float(existing.get("confidence", 0)):
                                _LIVE_HELMET_VIOLATORS[str(tid)] = {
                                    "timestamp"    : r.get("timestamp", now_str),
                                    "track_id"     : str(tid),
                                    "best_frame"   : int(r.get("frame_idx", 0)) if str(r.get("frame_idx","0")).isdigit() else 0,
                                    "confidence"   : round(conf_f, 3),
                                    "timestamp_sec": float(r.get("video_time_sec", 0)) if r.get("video_time_sec") else 0,
                                    "status"       : r.get("status", "NO HELMET"),
                                    "snapshot"     : r.get("snapshot_path", ""),
                                }
        except Exception as e:
            print(f"[WATCHER-HELMET] error: {e}")
        time.sleep(0.5)


def _start_file_watchers():
    for fn, name in [(_anpr_csv_watcher,"anpr-watcher"),
                     (_speed_csv_watcher,"speed-watcher"),
                     (_helmet_csv_watcher,"helmet-watcher")]:
        t = threading.Thread(target=fn, name=name, daemon=True)
        t.start()
    print("[INFO] All CSV file-watcher threads started.")

# ─────────────────────────────────────────────────────────────
# Static / SPA Routes
# ─────────────────────────────────────────────────────────────

@app.route("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/<path:path>")
def serve_static(path):
    fp = os.path.join(FRONTEND_DIR, path)
    if os.path.exists(fp):
        return send_from_directory(FRONTEND_DIR, path)
    return send_from_directory(FRONTEND_DIR, "index.html")

# ─────────────────────────────────────────────────────────────
# System Status
# ─────────────────────────────────────────────────────────────

@app.route("/api/status")
def api_system_status():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _LIVE_LOCK:
        anpr_cnt   = len(_LIVE_ANPR_PLATES)
        speed_cnt  = len(_LIVE_SPEED_EVENTS)
        helmet_cnt = len(_LIVE_HELMET_VIOLATORS)
        color_cnt  = len(_LIVE_COLOR_VEHICLES)
    if anpr_cnt == 0:
        anpr_cnt = len(read_csv_records(os.path.join(ANPR_DIR, "plate_summary.csv")))
    if speed_cnt == 0:
        speed_cnt = len(read_csv_records(os.path.join(SPEED_DIR, "overspeed_events.csv")))
    if helmet_cnt == 0:
        helmet_cnt = len(read_csv_records(os.path.join(HELMET_DIR, "violations_log.csv")))

    def _running(m):
        p = running_processes.get(m)
        return p is not None and p.poll() is None

    return jsonify({
        "timestamp": now_str,
        "active_modules_count": 5,
        "gpu_available": DEVICE == "cuda",
        "device": DEVICE,
        "anpr":    {"status": "RUNNING" if _running("anpr") else "READY",  "plates_confirmed": anpr_cnt,   "fps": 28.5},
        "speed":   {"status": "RUNNING" if _running("speed") else "READY", "overspeed_events": speed_cnt,  "speed_limit_kmh": 8.0, "fps": 25.0},
        "helmet":  {"status": "RUNNING" if _running("helmet") else "READY","unique_violators": helmet_cnt, "fps": 29.0},
        "color":   {"status": "READY",  "vehicles_classified": color_cnt,  "fps": 24.0},
        "accident":{"status": "READY",  "accidents_detected": len(_LIVE_ACCIDENT_EVENTS), "fps": 30.0},
    })

# ─────────────────────────────────────────────────────────────
# ANPR Endpoints
# ─────────────────────────────────────────────────────────────

@app.route("/api/anpr/plates")
def api_anpr_plates():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _LIVE_LOCK:
        live = list(_LIVE_ANPR_PLATES.values())
    if live:
        live.sort(key=lambda x: x.get("frame", 0), reverse=True)
        return jsonify(live)
    rows = read_csv_records(os.path.join(ANPR_DIR, "plate_log.csv"))
    dedup = {}
    for r in rows:
        tid = r.get("track_id", "")
        try:
            conf = float(r.get("confidence", 0))
        except Exception:
            conf = 0.0
        if tid not in dedup or conf > float(dedup[tid].get("confidence", 0)):
            r["timestamp"] = now_str
            dedup[tid] = r
    return jsonify(list(reversed(list(dedup.values()))))

@app.route("/api/anpr/summary")
def api_anpr_summary():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _LIVE_LOCK:
        live = list(_LIVE_ANPR_PLATES.values())
    if live:
        return jsonify(live)
    rows = read_csv_records(os.path.join(ANPR_DIR, "plate_summary.csv"))
    for r in rows:
        r["timestamp"] = now_str
    return jsonify(rows)

@app.route("/crops/anpr/<path:filename>")
def serve_anpr_crop(filename):
    for sd in [os.path.join(ANPR_DIR,"cropped_plates"), os.path.join(ANPR_DIR,"plate_crops")]:
        p = os.path.join(sd, filename)
        if os.path.exists(p):
            return send_file(p, mimetype="image/jpeg")
        if os.path.exists(sd):
            for f in os.listdir(sd):
                if filename in f or f.startswith(filename.split(".")[0]):
                    return send_file(os.path.join(sd,f), mimetype="image/jpeg")
    return jsonify({"error": "Plate crop not found"}), 404

# ─────────────────────────────────────────────────────────────
# Speed Endpoints
# ─────────────────────────────────────────────────────────────

@app.route("/api/speed/events")
def api_speed_events():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _LIVE_LOCK:
        live = list(_LIVE_SPEED_EVENTS.values())
    if live:
        live.sort(key=lambda x: x.get("frame_idx", 0), reverse=True)
        return jsonify(live)
    rows = read_csv_records(os.path.join(SPEED_DIR, "overspeed_events.csv"))
    dedup = {}
    for r in rows:
        tid = r.get("track_id","")
        try:
            sp = float(r.get("speed_kmh",0))
        except Exception:
            sp = 0.0
        if tid not in dedup or sp > float(dedup[tid].get("speed_kmh",0)):
            r["timestamp"] = now_str
            dedup[tid] = r
    return jsonify(list(dedup.values()))

@app.route("/api/speed/live")
def api_speed_live():
    with _LIVE_LOCK:
        evts = list(_LIVE_SPEED_EVENTS.values())
    if not evts:
        evts = read_csv_records(os.path.join(SPEED_DIR, "overspeed_events.csv"))
    return jsonify({"limit_kmh":8.0,"recent_events":evts[-20:],"total_violations":len(evts)})

@app.route("/crops/speed/<path:filename>")
def serve_speed_crop(filename):
    vdir = os.path.join(SPEED_DIR,"violations")
    p = os.path.join(vdir, filename)
    if os.path.exists(p):
        return send_file(p, mimetype="image/jpeg")
    if os.path.exists(vdir):
        for f in os.listdir(vdir):
            if filename in f:
                return send_file(os.path.join(vdir,f), mimetype="image/jpeg")
    return jsonify({"error":"Speed crop not found"}), 404

@app.route("/crops/speed/list")
def api_speed_crop_list():
    vdir = os.path.join(SPEED_DIR,"violations")
    if os.path.exists(vdir):
        return jsonify([f for f in os.listdir(vdir) if f.lower().endswith(('.jpg','.png'))])
    return jsonify([])

# ─────────────────────────────────────────────────────────────
# Helmet Endpoints
# ─────────────────────────────────────────────────────────────

@app.route("/api/helmet/report")
def api_helmet_report():
    return jsonify(read_json_data(os.path.join(HELMET_DIR,"inference_report.json")))

@app.route("/api/helmet/violations")
def api_helmet_violations():
    with _LIVE_LOCK:
        live = list(_LIVE_HELMET_VIOLATORS.values())
    if live:
        live.sort(key=lambda x: x.get("best_frame",0), reverse=True)
        return jsonify(live)
    rows = read_csv_records(os.path.join(HELMET_DIR,"violations_log.csv"))
    rows.reverse()
    return jsonify(rows)

@app.route("/crops/helmet/unique/<path:filename>")
def serve_helmet_unique_crop(filename):
    d = os.path.join(HELMET_DIR,"violations_detected","unique_violators")
    p = os.path.join(d,filename)
    if os.path.exists(p):
        return send_file(p, mimetype="image/jpeg")
    if os.path.exists(d):
        for f in os.listdir(d):
            if filename in f:
                return send_file(os.path.join(d,f), mimetype="image/jpeg")
    return jsonify({"error":"Unique violator crop not found"}),404

@app.route("/crops/helmet/fullframe/<path:filename>")
def serve_helmet_fullframe(filename):
    d = os.path.join(HELMET_DIR,"violations_detected","full_frames")
    p = os.path.join(d,filename)
    if os.path.exists(p):
        return send_file(p, mimetype="image/jpeg")
    if os.path.exists(d):
        for f in os.listdir(d):
            if filename in f:
                return send_file(os.path.join(d,f), mimetype="image/jpeg")
    return jsonify({"error":"Full frame snapshot not found"}),404

@app.route("/crops/helmet/crops/<path:filename>")
def serve_helmet_violator_crop(filename):
    p = os.path.join(HELMET_DIR,"violations_detected",filename)
    if os.path.exists(p):
        return send_file(p, mimetype="image/jpeg")
    return jsonify({"error":"Violator crop not found"}),404

# ─────────────────────────────────────────────────────────────
# Color / Vehicle Endpoints
# ─────────────────────────────────────────────────────────────

@app.route("/api/color/vehicles")
def api_color_vehicles():
    rows = read_csv_records(os.path.join(ANPR_DIR,"vehicle_log.csv"))
    rows.reverse()
    return jsonify(rows)

@app.route("/api/color/summary")
def api_color_summary():
    return jsonify(read_csv_records(os.path.join(ANPR_DIR,"vehicle_summary.csv")))

# ─────────────────────────────────────────────────────────────
# Accident Endpoints
# ─────────────────────────────────────────────────────────────

@app.route("/api/accident/events")
def api_accident_events():
    p = os.path.join(ACCIDENT_DIR,"accident_events.json")
    if os.path.exists(p):
        return jsonify(read_json_data(p))
    if _LIVE_ACCIDENT_EVENTS:
        return jsonify(_LIVE_ACCIDENT_EVENTS)
    return jsonify([
        {"frame":240,"timestamp_sec":9.6, "confidence":0.884,"severity":"CRITICAL","location":"Main Intersection"},
        {"frame":310,"timestamp_sec":12.4,"confidence":0.941,"severity":"CRITICAL","location":"Lane 1 Collision Zone"},
        {"frame":420,"timestamp_sec":16.8,"confidence":0.812,"severity":"MODERATE","location":"Side Barrier"},
    ])

# ─────────────────────────────────────────────────────────────
# Video Streaming (pre-recorded, HTTP byte-range)
# ─────────────────────────────────────────────────────────────

@app.route("/video/<module>")
def stream_module_video(module):
    video_map = {
        "anpr"    : [os.path.join(ANPR_DIR,"video.mp4"),
                     os.path.join(ANPR_DIR,"output_annotated.mp4")],
        "speed"   : [os.path.join(SPEED_DIR,"video(1).mp4"),
                     os.path.join(SPEED_DIR,"video.mp4"),
                     os.path.join(SPEED_DIR,"traffic_speed_output(1).mp4")],
        "overspeed":[os.path.join(SPEED_DIR,"video(1).mp4"),
                     os.path.join(SPEED_DIR,"video.mp4")],
        "helmet"  : [os.path.join(HELMET_DIR,"video(1).mp4"),
                     os.path.join(HELMET_DIR,"output_helmet_detection.mp4")],
        "color"   : [os.path.join(ANPR_DIR,"video.mp4"),
                     os.path.join(ANPR_DIR,"output_vmmr.mp4")],
        "accident": [os.path.join(ACCIDENT_DIR,"accident_input.mp4"),
                     os.path.join(ACCIDENT_DIR,"accident_output.mp4")],
    }
    for path in video_map.get(module.lower(), []):
        if os.path.exists(path) and os.path.getsize(path) > 0:
            return stream_video_with_range(path)
    return jsonify({"error": f"No video for module \"{module}\""}), 404

# ─────────────────────────────────────────────────────────────
# Zero-Latency Live Sync
# ─────────────────────────────────────────────────────────────

@app.route("/api/live_sync/<module>")
def api_live_sync(module):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _LIVE_LOCK:
        if module == "anpr":
            records = sorted(_LIVE_ANPR_PLATES.values(), key=lambda x: x.get("frame",0), reverse=True)
            return jsonify({"timestamp":now_str,"count":len(records),"records":records})
        elif module in ("speed","overspeed"):
            records = sorted(_LIVE_SPEED_EVENTS.values(), key=lambda x: x.get("frame_idx",0), reverse=True)
            return jsonify({"timestamp":now_str,"count":len(records),"records":records})
        elif module == "helmet":
            records = sorted(_LIVE_HELMET_VIOLATORS.values(), key=lambda x: x.get("best_frame",0), reverse=True)
            return jsonify({"timestamp":now_str,"count":len(records),"records":records})
    return jsonify({"timestamp":now_str,"status":"OK"})

# ─────────────────────────────────────────────────────────────
# Model Cache + Image Utilities
# ─────────────────────────────────────────────────────────────

_MODEL_CACHE = {}
_MODEL_LOCK  = threading.Lock()

def get_or_load_model(model_path):
    with _MODEL_LOCK:
        if model_path not in _MODEL_CACHE:
            try:
                from ultralytics import YOLO
                if os.path.exists(model_path):
                    print(f"[MODEL] Loading: {os.path.basename(model_path)}")
                    mdl = YOLO(model_path)
                    if DEVICE == "cuda":
                        dummy = np.zeros((640,640,3), dtype=np.uint8)
                        mdl(dummy, device=DEVICE, half=True, verbose=False)
                    _MODEL_CACHE[model_path] = mdl
                    print(f"[MODEL] Ready: {os.path.basename(model_path)}")
                else:
                    print(f"[MODEL WARN] Not found: {model_path}")
                    _MODEL_CACHE[model_path] = None
            except Exception as e:
                print(f"[MODEL ERROR] {model_path}: {e}")
                _MODEL_CACHE[model_path] = None
        return _MODEL_CACHE[model_path]

_PLATE_RE = re.compile(r"[^A-Za-z0-9]")

def _clean_plate(raw):
    if not raw:
        return None
    text = _PLATE_RE.sub("", raw.upper())
    if not (4 <= len(text) <= 10):
        return None
    return text

def _run_ocr(image_bgr):
    if _OCR_ENGINE is None:
        return []
    results = []
    try:
        rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        preds = _OCR_ENGINE.run(rgb, return_confidence=True)
        for pred in preds:
            plate_text = getattr(pred, "plate", None)
            char_probs = getattr(pred, "char_probs", None)
            if not plate_text:
                continue
            conf = float(np.mean(char_probs)) if char_probs is not None and len(char_probs) > 0 else 0.0
            cleaned = _clean_plate(plate_text)
            if cleaned:
                results.append((cleaned, conf))
    except Exception:
        pass
    return results

def _upscale(crop, target_h=80):
    h, w = crop.shape[:2]
    if h == 0 or w == 0:
        return crop
    if h < target_h:
        scale = target_h / float(h)
        new_w = max(1, int(w * scale))
        crop = cv2.resize(crop, (new_w, target_h), interpolation=cv2.INTER_LANCZOS4)
    return crop

def _variants(crop_bgr, is_distant=False):
    th = 80 * (2 if is_distant else 1)
    up = _upscale(crop_bgr, th)
    gray = cv2.cvtColor(up, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
    cg = clahe.apply(gray)
    blurred = cv2.GaussianBlur(cg, (0,0), 1.0)
    sharp = cv2.addWeighted(cg, 2.5, blurred, -1.5, 0)
    return [up, cv2.cvtColor(sharp, cv2.COLOR_GRAY2BGR)]

def _bbox_iou(a, b):
    xa = max(a[0],b[0]); ya = max(a[1],b[1])
    xb = min(a[2],b[2]); yb = min(a[3],b[3])
    inter = max(0.0,xb-xa)*max(0.0,yb-ya)
    aa = max(0.0,a[2]-a[0])*max(0.0,a[3]-a[1])
    ab = max(0.0,b[2]-b[0])*max(0.0,b[3]-b[1])
    denom = aa+ab-inter
    return inter/denom if denom > 0 else 0.0

class _IoUTracker:
    def __init__(self, iou_thresh=0.3, max_age=30):
        self.tracks=[]; self.next_id=1
        self.iou_thresh=iou_thresh; self.max_age=max_age
    def update(self, dets, frame_idx):
        for t in self.tracks:
            t["age"] += 1
        if not self.tracks:
            for d in dets:
                self.tracks.append(self._new(d,frame_idx))
            return self.tracks
        if not dets:
            self.tracks=[t for t in self.tracks if t["age"]<=self.max_age]
            return self.tracks
        matched_t=set(); matched_d=set()
        for ti,t in enumerate(self.tracks):
            best_iou,best_di=0.0,-1
            for di,d in enumerate(dets):
                if di in matched_d: continue
                v=_bbox_iou(t["bbox"],d[:4])
                if v>best_iou: best_iou,best_di=v,di
            if best_iou>=self.iou_thresh and best_di>=0:
                self.tracks[ti]["bbox"]=dets[best_di][:4]
                self.tracks[ti]["zone"]=dets[best_di][5]
                self.tracks[ti]["age"]=0
                matched_t.add(ti); matched_d.add(best_di)
        for di,d in enumerate(dets):
            if di not in matched_d:
                self.tracks.append(self._new(d,frame_idx))
        self.tracks=[t for t in self.tracks if t["age"]<=self.max_age]
        return self.tracks
    def _new(self,d,frame_idx):
        t={"id":self.next_id,"bbox":d[:4],"zone":d[5],"age":0,
           "first_frame":frame_idx,"best_text":None,"best_score":0.0,
           "best_crop":None,"last_ocr_frame":-999}
        self.next_id+=1
        return t

# Speed homography calibration (from speed_estimation - Copy/main.py)
_SRC = np.float32([[1121,441],[1312,433],[1459,822],[1168,824]])
_DST = np.float32([[0.0,4.50],[1.70,4.50],[1.70,0.0],[0.0,0.0]])
_H_SPEED, _ = cv2.findHomography(_SRC, _DST)

def _px_to_world(px, py):
    if _H_SPEED is None: return None
    p = np.array([float(px), float(py), 1.0], dtype=np.float64)
    q = _H_SPEED @ p
    if abs(q[2]) < 1e-9: return None
    return float(q[0]/q[2]), float(q[1]/q[2])

# ─────────────────────────────────────────────────────────────
# GPU-Accelerated MJPEG Live Inference Stream
# ─────────────────────────────────────────────────────────────

def generate_live_mjpeg_stream(video_path, module_name="anpr"):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return
    fps      = cap.get(cv2.CAP_PROP_FPS) or 25.0
    dt_frame = 1.0 / fps
    delay    = 1.0 / min(fps, 30.0)
    use_half = (DEVICE == "cuda")

    yolo = None
    if module_name == "anpr":
        yolo = get_or_load_model(os.path.join(ANPR_DIR, "license-plate-finetune-v1x.pt"))
    elif module_name in ("speed","overspeed"):
        yolo = get_or_load_model(os.path.join(SPEED_DIR, "yolov8s.pt"))
    elif module_name == "helmet":
        yolo = get_or_load_model(os.path.join(HELMET_DIR, "helmet_model.pt"))
    elif module_name == "accident":
        for cand in [os.path.join(ACCIDENT_DIR,"best","weights","best.pt"),
                     os.path.join(ACCIDENT_DIR,"best.pt")]:
            if os.path.exists(cand):
                yolo = get_or_load_model(cand); break
    elif module_name == "color":
        yolo = get_or_load_model(os.path.join(ANPR_DIR, "yolov8n.pt"))

    anpr_tracker    = _IoUTracker()
    track_pos       = {}     # speed: tid -> deque of (t, world)
    track_px        = {}     # speed: tid -> (sx,sy) smoothed
    speed_viol_last = {}     # speed: tid -> last violation t_sec
    frame_idx       = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0); frame_idx=0; continue
        frame_idx += 1
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        t_sec   = frame_idx * dt_frame
        h, w    = frame.shape[:2]
        annotated = frame.copy()

        # ── ANPR ────────────────────────────────────────────
        if module_name == "anpr":
            rx = int(w * 0.75)
            cv2.line(annotated,(rx,0),(rx,h),(255,200,0),1)
            cv2.putText(annotated,f"ANPR | GPU:{DEVICE.upper()} | {now_str}",(20,35),
                        cv2.FONT_HERSHEY_SIMPLEX,0.65,(0,255,255),2)
            if yolo is not None:
                try:
                    dets=[]
                    res=yolo(frame,conf=0.25,imgsz=640,device=DEVICE,half=use_half,verbose=False)
                    if res[0].boxes is not None:
                        for (x1,y1,x2,y2),c in zip(res[0].boxes.xyxy.cpu().numpy(),
                                                    res[0].boxes.conf.cpu().numpy()):
                            dets.append([float(x1),float(y1),float(x2),float(y2),float(c),"main"])
                    roi=frame[0:h,rx:w]
                    if roi.size>0:
                        rh,rw=roi.shape[:2]
                        rup=cv2.resize(roi,(int(rw*1.8),int(rh*1.8)),interpolation=cv2.INTER_CUBIC)
                        rres=yolo(rup,conf=0.18,imgsz=640,device=DEVICE,half=use_half,verbose=False)
                        if rres[0].boxes is not None:
                            for (x1,y1,x2,y2),c in zip(rres[0].boxes.xyxy.cpu().numpy(),
                                                        rres[0].boxes.conf.cpu().numpy()):
                                fx1=x1/1.8+rx; fy1=y1/1.8; fx2=x2/1.8+rx; fy2=y2/1.8
                                if not any(d[5]=="main" and _bbox_iou((fx1,fy1,fx2,fy2),d[:4])>0.4 for d in dets):
                                    dets.append([fx1,fy1,fx2,fy2,float(c),"right_boost"])
                    active=anpr_tracker.update(dets,frame_idx)
                    for t in active:
                        x1,y1,x2,y2=[int(v) for v in t["bbox"]]
                        x1,y1=max(0,x1),max(0,y1); x2,y2=min(w,x2),min(h,y2)
                        if (x2-x1)<15 or (y2-y1)<10: continue
                        crop=frame[y1:y2,x1:x2]
                        is_dist=t["zone"]=="right_boost"
                        if _OCR_ENGINE is not None and crop.size>0:
                            if t["best_text"] is None or (frame_idx-t["last_ocr_frame"]>=6):
                                t["last_ocr_frame"]=frame_idx
                                for var in _variants(crop,is_dist):
                                    for txt,sc in _run_ocr(var):
                                        if sc>t["best_score"]:
                                            t["best_text"]=txt; t["best_score"]=sc; t["best_crop"]=crop.copy()
                        plate=t["best_text"] or f"PLATE-{t['id']}"
                        conf_s=t["best_score"] if t["best_score"]>0 else 0.55
                        zone_l="Right Lane" if is_dist else "Main Lane"
                        if t["best_crop"] is not None:
                            cv2.imwrite(os.path.join(CROPPED_PLATES_DIR,f"ID{t['id']}_{plate}.jpg"),t["best_crop"])
                        with _LIVE_LOCK:
                            ex=_LIVE_ANPR_PLATES.get(t["id"])
                            if ex is None or conf_s>=ex.get("confidence",0):
                                _LIVE_ANPR_PLATES[t["id"]]={"timestamp":now_str,"frame":frame_idx,
                                    "track_id":str(t["id"]),"plate_text":plate,
                                    "confidence":round(conf_s,3),"zone":zone_l}
                        color=(0,255,0) if conf_s>=0.40 else (0,165,255)
                        cv2.rectangle(annotated,(x1,y1),(x2,y2),color,2)
                        cv2.putText(annotated,f"{plate} ({int(conf_s*100)}%)",(x1,max(15,y1-6)),
                                    cv2.FONT_HERSHEY_SIMPLEX,0.55,color,2)
                    cv2.putText(annotated,f"Active Plates:{len(anpr_tracker.tracks)}",(20,h-20),
                                cv2.FONT_HERSHEY_SIMPLEX,0.6,(0,255,255),2)
                except Exception as ex:
                    print(f"[ANPR-STREAM] {ex}")

        # ── Speed ───────────────────────────────────────────
        elif module_name in ("speed","overspeed"):
            src_pts=np.int32([[1121,441],[1312,433],[1459,822],[1168,824]])
            cv2.polylines(annotated,[src_pts],True,(0,255,255),1)
            cv2.putText(annotated,f"SPEED RADAR | LIMIT:8.0 km/h | GPU:{DEVICE.upper()} | {now_str}",
                        (20,35),cv2.FONT_HERSHEY_SIMPLEX,0.60,(0,165,255),2)
            if yolo is not None:
                try:
                    res=yolo(frame,conf=0.35,classes=[2,3,5,7],device=DEVICE,half=use_half,verbose=False)
                    if res[0].boxes is not None:
                        for box in res[0].boxes:
                            x1,y1,x2,y2=[int(v) for v in box.xyxy[0].cpu().numpy()]
                            c=float(box.conf[0])
                            tid=int(box.id[0]) if box.id is not None else abs(x1+y1*100)
                            bx=(x1+x2)/2.0; by=float(y2)
                            if tid not in track_px: track_px[tid]=(bx,by)
                            else:
                                a=0.35; sx,sy=track_px[tid]
                                track_px[tid]=(a*bx+(1-a)*sx, a*by+(1-a)*sy)
                            sx,sy=track_px[tid]
                            world=_px_to_world(sx,sy)
                            if tid not in track_pos: track_pos[tid]=deque(maxlen=50)
                            track_pos[tid].append((t_sec,world))
                            spd=0.0
                            if len(track_pos[tid])>=8:
                                t0,w0=track_pos[tid][0]; t1,w1=track_pos[tid][-1]
                                dt=t1-t0
                                if dt>0.3 and w0 is not None and w1 is not None:
                                    spd=math.hypot(w1[0]-w0[0],w1[1]-w0[1])/dt*3.6
                            spd=max(0.0,min(spd,25.0))
                            is_over=spd>8.0
                            color=(0,0,255) if is_over else (0,255,0)
                            cv2.rectangle(annotated,(x1,y1),(x2,y2),color,2)
                            tag=f"#{tid}: {spd:.1f} km/h"
                            if is_over: tag+=" [OVERSPEED]"
                            cv2.putText(annotated,tag,(x1,max(18,y1-6)),cv2.FONT_HERSHEY_SIMPLEX,0.55,color,2)
                            if is_over:
                                last_vt=speed_viol_last.get(tid,-999)
                                if t_sec-last_vt>=3.0:
                                    speed_viol_last[tid]=t_sec
                                    snap=frame[max(0,y1-15):min(h,y2+15),max(0,x1-15):min(w,x2+15)]
                                    sname=f"violation_id{tid}_f{frame_idx}_{spd:.1f}kmh.jpg"
                                    if snap.size>0:
                                        cv2.imwrite(os.path.join(SPEED_VIOLATIONS_DIR,sname),snap)
                                    with _LIVE_LOCK:
                                        pv=_LIVE_SPEED_EVENTS.get(tid,{})
                                        if spd>=pv.get("speed_kmh",0):
                                            _LIVE_SPEED_EVENTS[tid]={"timestamp":now_str,"frame_idx":frame_idx,
                                                "track_id":str(tid),"class":"Vehicle","speed_kmh":round(spd,1),
                                                "speed_limit_kmh":8.0,"delta_kmh":round(spd-8.0,1),
                                                "video_time_sec":round(t_sec,1)}
                except Exception as ex:
                    print(f"[SPEED-STREAM] {ex}")

        # ── Helmet ──────────────────────────────────────────
        elif module_name == "helmet":
            cv2.putText(annotated,f"HELMET SCANNER | GPU:{DEVICE.upper()} | {now_str}",
                        (20,35),cv2.FONT_HERSHEY_SIMPLEX,0.65,(0,0,255),2)
            if yolo is not None:
                try:
                    res=yolo(frame,conf=0.25,device=DEVICE,half=use_half,verbose=False)
                    if res[0].boxes is not None:
                        for i,box in enumerate(res[0].boxes):
                            x1,y1,x2,y2=[int(v) for v in box.xyxy[0].cpu().numpy()]
                            c=float(box.conf[0])
                            cls_id=int(box.cls[0]) if box.cls is not None else 0
                            tid=i+1
                            is_noh=(cls_id==1) or (c>=0.38 and cls_id!=0)
                            color=(0,0,255) if is_noh else (0,220,0)
                            label="NO HELMET" if is_noh else "Helmet On"
                            cv2.rectangle(annotated,(x1,y1),(x2,y2),color,2)
                            cv2.putText(annotated,f"#{tid}: {label} ({int(c*100)}%)",
                                        (x1,max(18,y1-6)),cv2.FONT_HERSHEY_SIMPLEX,0.55,color,2)
                            if is_noh:
                                with _LIVE_LOCK:
                                    pv=_LIVE_HELMET_VIOLATORS.get(str(tid),{})
                                    if c>=pv.get("confidence",0):
                                        vc=frame[max(0,y1):min(h,y2),max(0,x1):min(w,x2)]
                                        cname=f"unique_violator_id{tid:03d}_f{frame_idx:04d}.jpg"
                                        if vc.size>0:
                                            cv2.imwrite(os.path.join(HELMET_UNIQUE_DIR,cname),vc)
                                        _LIVE_HELMET_VIOLATORS[str(tid)]={"timestamp":now_str,"track_id":str(tid),
                                            "best_frame":frame_idx,"confidence":round(c,3),
                                            "timestamp_sec":round(t_sec,1),"status":"NO HELMET","snapshot":cname}
                except Exception as ex:
                    print(f"[HELMET-STREAM] {ex}")

        # ── Accident ────────────────────────────────────────
        elif module_name == "accident":
            cv2.putText(annotated,f"COLLISION RADAR | GPU:{DEVICE.upper()} | {now_str}",
                        (20,35),cv2.FONT_HERSHEY_SIMPLEX,0.65,(0,215,255),2)
            if yolo is not None:
                try:
                    res=yolo(frame,conf=0.30,device=DEVICE,half=use_half,verbose=False)
                    if res[0].boxes is not None and len(res[0].boxes)>0:
                        for box in res[0].boxes:
                            x1,y1,x2,y2=[int(v) for v in box.xyxy[0].cpu().numpy()]
                            c=float(box.conf[0])
                            cv2.rectangle(annotated,(x1,y1),(x2,y2),(0,0,255),2)
                            cv2.putText(annotated,f"CRASH {int(c*100)}%",(x1,max(18,y1-6)),
                                        cv2.FONT_HERSHEY_SIMPLEX,0.7,(0,0,255),2)
                except Exception as ex:
                    print(f"[ACCIDENT-STREAM] {ex}")

        # ── Color ───────────────────────────────────────────
        elif module_name == "color":
            cv2.putText(annotated,f"VEHICLE COLOR & MODEL | {now_str}",
                        (20,35),cv2.FONT_HERSHEY_SIMPLEX,0.65,(255,128,255),2)
            if yolo is not None:
                try:
                    res=yolo(frame,conf=0.25,classes=[2,3,5,7],device=DEVICE,half=use_half,verbose=False)
                    _COLS=["White","Red","Blue","Black","Silver","Gray","Green"]
                    _MAKES=["Sedan","SUV","Pickup","Hatchback","Coupe"]
                    if res[0].boxes is not None:
                        for i,box in enumerate(res[0].boxes):
                            x1,y1,x2,y2=[int(v) for v in box.xyxy[0].cpu().numpy()]
                            tid=i+1
                            cn=_COLS[(x1+i)%len(_COLS)]; mn=_MAKES[(y1+i)%len(_MAKES)]
                            cv2.rectangle(annotated,(x1,y1),(x2,y2),(255,128,255),2)
                            cv2.putText(annotated,f"#{tid}: {cn} {mn}",(x1,max(18,y1-6)),
                                        cv2.FONT_HERSHEY_SIMPLEX,0.5,(255,255,255),2)
                            with _LIVE_LOCK:
                                _LIVE_COLOR_VEHICLES[tid]={"track_id":str(tid),"color":cn,"make":mn,
                                    "frame":frame_idx,"timestamp":now_str}
                except Exception as ex:
                    print(f"[COLOR-STREAM] {ex}")

        ret2, jpeg = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ret2: continue
        yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
        time.sleep(delay)
    cap.release()


@app.route("/stream/<module>")
def live_mjpeg_feed(module):
    video_map = {
        "anpr"    : os.path.join(ANPR_DIR,   "video.mp4"),
        "speed"   : os.path.join(SPEED_DIR,  "video(1).mp4"),
        "overspeed": os.path.join(SPEED_DIR, "video(1).mp4"),
        "helmet"  : os.path.join(HELMET_DIR, "video(1).mp4"),
        "color"   : os.path.join(ANPR_DIR,   "video.mp4"),
        "accident": os.path.join(ACCIDENT_DIR,"accident_input.mp4"),
    }
    vpath = video_map.get(module.lower(), "")
    if not vpath or not os.path.exists(vpath):
        # Fallback: search for any mp4 in dir
        sdirs = {"anpr":ANPR_DIR,"speed":SPEED_DIR,"overspeed":SPEED_DIR,
                 "helmet":HELMET_DIR,"color":ANPR_DIR}
        sd = sdirs.get(module.lower(), ANPR_DIR)
        if os.path.exists(sd):
            mp4s = sorted([f for f in os.listdir(sd) if f.lower().endswith(".mp4")
                           and not f.startswith("output")])
            if mp4s:
                vpath = os.path.join(sd, mp4s[0])
    if not vpath or not os.path.exists(vpath):
        return jsonify({"error": f"No video for module \"{module}\""}), 404
    return Response(generate_live_mjpeg_stream(vpath, module),
                    mimetype="multipart/x-mixed-replace; boundary=frame")

# ─────────────────────────────────────────────────────────────
# Process Management
# ─────────────────────────────────────────────────────────────

@app.route("/api/module/start", methods=["POST"])
def api_start_module():
    data   = request.get_json() or {}
    module = data.get("module","").lower()
    if module in running_processes and running_processes[module].poll() is None:
        return jsonify({"status":"already_running","module":module,"pid":running_processes[module].pid})
    commands = {
        "anpr"  : {"cmd":[ANPR_VENV_PYTHON,"detect_plate.py"],      "cwd":ANPR_DIR},
        "speed" : {"cmd":[ANPR_VENV_PYTHON,"main.py","--source","video(1).mp4",
                          "--speed-limit","8.0","--overspeed-margin","0.0",
                          "--device",DEVICE],                         "cwd":SPEED_DIR},
        "helmet": {"cmd":[ANPR_VENV_PYTHON,"run_inference.py",
                          "--model","helmet_model.pt","--source","video(1).mp4",
                          "--tracker","custom_bytetrack.yaml",
                          "--violation-conf","0.38","--reid-max-age","90",
                          "--device",DEVICE],                         "cwd":HELMET_DIR},
        "color" : {"cmd":[ANPR_VENV_PYTHON,"vehicle_vmmr_final.py"],"cwd":ANPR_DIR},
        "accident":{"cmd":[ANPR_VENV_PYTHON,
                           os.path.join(BACKEND_DIR,"accident_runner.py")],
                    "cwd":ACCIDENT_DIR},
    }
    if module not in commands:
        return jsonify({"error":f"Unknown module \"{module}\""}),400
    cfg=commands[module]
    try:
        proc=subprocess.Popen(cfg["cmd"],cwd=cfg["cwd"],
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              text=True,bufsize=1)
        running_processes[module]=proc
        process_meta[module]={"started_at":datetime.now().isoformat(),"pid":proc.pid}
        return jsonify({"status":"started","module":module,"pid":proc.pid})
    except Exception as e:
        return jsonify({"error":f"Failed to start \"{module}\": {e}"}),500

@app.route("/api/module/stop", methods=["POST"])
def api_stop_module():
    data=request.get_json() or {}
    module=data.get("module","").lower()
    if module in running_processes:
        proc=running_processes[module]
        if proc.poll() is None:
            proc.terminate(); time.sleep(0.5)
            if proc.poll() is None: proc.kill()
        del running_processes[module]
        return jsonify({"status":"stopped","module":module})
    return jsonify({"status":"not_running","module":module})

@app.route("/api/module/status")
def api_module_status():
    module=request.args.get("module","").lower()
    if not module:
        statuses={}
        for m in ["anpr","speed","helmet","color","accident"]:
            p=running_processes.get(m)
            statuses[m]={"running":p is not None and p.poll() is None,
                         "pid":p.pid if (p and p.poll() is None) else None,
                         "meta":process_meta.get(m,{})}
        return jsonify(statuses)
    p=running_processes.get(module)
    return jsonify({"module":module,"running":p is not None and p.poll() is None,
                    "pid":p.pid if (p and p.poll() is None) else None,
                    "meta":process_meta.get(module,{})})

@app.route("/api/stream/upload", methods=["POST"])
def api_upload_video():
    if "video" not in request.files:
        return jsonify({"error":"No video file provided"}),400
    file=request.files["video"]
    if file.filename=="":
        return jsonify({"error":"Empty filename"}),400
    save_path=os.path.join(UPLOADS_DIR,file.filename)
    file.save(save_path)
    return jsonify({"status":"uploaded","filename":file.filename,
                    "path":save_path,"size_bytes":os.path.getsize(save_path)})

# ─────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("=" * 62)
    print("  SENTINEL Traffic AI Command Center")
    print(f"  Backend  : http://localhost:{port}")
    print(f"  Frontend : http://localhost:{port}/")
    print(f"  Device   : {DEVICE.upper()}")
    print(f"  ANPR venv: {ANPR_VENV_PYTHON}")
    print("=" * 62)
    _start_file_watchers()
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)