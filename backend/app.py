"""
FastAPI Server & REST API for ITMS Command Center
Serves the web dashboard, streaming video feed, telemetry APIs, and TextBee webhook controls.
"""
import os
import shutil
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.config import UPLOADS_DIR, CROPS_DIR, BASE_DIR
from backend.ai_engine.unified_pipeline import pipeline
from backend.services.textbee_service import textbee_service
from backend.db.mock_db import db

app = FastAPI(title="Sentinel ITMS AI Command Center", version="2.0.0")

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Static Directories
STATIC_DIR = os.path.join(BASE_DIR, "frontend")
app.mount("/static/crops", StaticFiles(directory=CROPS_DIR), name="crops")
app.mount("/static/ui", StaticFiles(directory=STATIC_DIR), name="ui")

# Pydantic Schemas
class SpeedLimitPayload(BaseModel):
    speed_limit: float

class ModuleTogglePayload(BaseModel):
    anpr: bool = True
    speed: bool = True
    helmet: bool = True
    vmmr: bool = True
    accident: bool = True

class VideoSourcePayload(BaseModel):
    source: str

class TestSmsPayload(BaseModel):
    phone: str = "+923055541713"
    message: str = "[ALERT] Sentinel ITMS Webhook connection verified on your Jazz terminal."

class PhoneConfigPayload(BaseModel):
    phone: str

# Web Routes
@app.get("/")
async def get_index():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return JSONResponse({"status": "ITMS Backend Running. Frontend index.html loading..."})

@app.get("/video_feed")
def video_feed():
    """Returns real-time MJPEG live stream with AI overlays."""
    return StreamingResponse(
        pipeline.generate_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )

@app.get("/api/analytics")
def get_analytics():
    """Returns dashboard overview analytics and chart data."""
    return db.get_dashboard_metrics()

@app.get("/api/telemetry")
def get_telemetry():
    """Returns live telemetry (FPS, active vehicles, current speed limit)."""
    return {
        "telemetry": pipeline.latest_telemetry,
        "speed_limit": pipeline.speed_engine.speed_limit_kmh,
        "active_modules": pipeline.active_modules,
        "current_video": os.path.basename(pipeline.current_video_path)
    }

@app.get("/api/violations")
def get_violations():
    """Returns all recorded violation events."""
    return {"violations": db.violations}

@app.get("/api/anpr")
def get_anpr():
    """Returns ANPR plate reads."""
    return {"anpr_records": db.anpr_records}

@app.post("/api/config/speed_limit")
def update_speed_limit(payload: SpeedLimitPayload):
    """Allows the security officer to adjust the speed limit in real-time."""
    pipeline.set_speed_limit(payload.speed_limit)
    return {"status": "success", "new_speed_limit": payload.speed_limit}

@app.post("/api/config/modules")
def update_active_modules(payload: ModuleTogglePayload):
    """Toggles which AI detection modules are active."""
    pipeline.set_active_modules(payload.dict())
    return {"status": "success", "active_modules": pipeline.active_modules}

@app.post("/api/config/video_source")
def switch_video_source(payload: VideoSourcePayload):
    """Switches the active video source."""
    pipeline.load_video_source(payload.source)
    return {"status": "success", "active_video": os.path.basename(pipeline.current_video_path)}

@app.post("/api/upload_video")
async def upload_video(file: UploadFile = File(...)):
    """Uploads a custom video file and loads it into the inference engine."""
    dest_path = os.path.join(UPLOADS_DIR, file.filename)
    with open(dest_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    pipeline.load_video_source(dest_path)
    return {
        "status": "success",
        "filename": file.filename,
        "message": "Video uploaded and inference initialized."
    }

@app.post("/api/config/recipient_phone")
def set_recipient_phone(payload: PhoneConfigPayload):
    """Updates the global recipient phone number for violation alerts."""
    normalized = textbee_service.normalize_phone(payload.phone)
    textbee_service.default_recipient = normalized
    return {"status": "success", "recipient_phone": normalized}

@app.post("/api/alerts/test")
def test_sms_alert(payload: TestSmsPayload):
    """Sends a test SMS to the security officer via TextBee."""
    res = textbee_service.send_sms(
        phone=payload.phone,
        message=payload.message,
        recipient_name="Officer Jazz Terminal",
        module="System Diagnostic",
        severity="Low"
    )
    return res

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.app:app", host="0.0.0.0", port=8000, reload=True)
