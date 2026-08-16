"""
TextBee SMS Webhook & Notification Service
Sends automated incident SMS alerts to security officers via TextBee Gateway.
"""
import requests
import json
import time
from backend.config import TEXTBEE_CONFIG
from backend.db.mock_db import db

class TextBeeService:
    def __init__(self):
        self.api_key = TEXTBEE_CONFIG["api_key"]
        self.device_id = TEXTBEE_CONFIG["device_id"]
        self.api_url = TEXTBEE_CONFIG["api_url"]
        self.rules = TEXTBEE_CONFIG["rules"]
        self.last_sent_cache = {}  # key -> timestamp (debounce duplicate alerts)
        self.debounce_seconds = 30.0 # 30s cooldown per unique vehicle/plate

    def normalize_phone(self, phone: str) -> str:
        """Converts local Pakistani numbers (e.g. 03055541713) to international format (+923055541713)."""
        clean = "".join([c for c in phone if c.isdigit() or c == '+'])
        if clean.startswith("03"):
            return "+92" + clean[1:]
        elif clean.startswith("92") and not clean.startswith("+"):
            return "+" + clean
        elif clean.startswith("3") and len(clean) == 10:
            return "+92" + clean
        elif not clean.startswith("+"):
            return "+" + clean
        return clean

    def send_sms(self, phone: str, message: str, recipient_name: str = "Patrol Officer", module: str = "Traffic Alert", severity: str = "High"):
        """Sends an SMS through TextBee Gateway."""
        target_phone = self.normalize_phone(phone or self.recipient)
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        payload = {
            "recipients": [target_phone],
            "message": message
        }
        
        status = "Pending"
        status_code = 0
        try:
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=8.0)
            status_code = response.status_code
            if response.status_code in [200, 201]:
                status = "Delivered"
                print(f"[TextBee SMS] Successfully sent to {phone}: {message[:40]}...")
            else:
                status = "Failed"
                print(f"[TextBee SMS] Error ({status_code}): {response.text}")
        except Exception as e:
            status = "Failed (Timeout/Offline)"
            status_code = 500
            print(f"[TextBee SMS] Exception during send: {e}")

        # Record in database log
        db.add_sms_log({
            "module": module,
            "severity": severity,
            "recipient_name": recipient_name,
            "recipient_phone": phone,
            "message": message,
            "status": status,
            "response_code": status_code
        })

        return {"success": status == "Delivered", "status": status, "status_code": status_code}

    def trigger_violation_alert(self, violation_type: str, details: dict, recipient_phone: str = None):
        """Checks rules and debounces before sending real-time violation SMS."""
        phone = recipient_phone or TEXTBEE_CONFIG["default_recipient"]
        
        # Debounce key (e.g. track_id or plate_number)
        plate = details.get("plate_number", "UNKNOWN")
        track_id = details.get("track_id", "0")
        cache_key = f"{violation_type}_{plate}_{track_id}"
        
        now = time.time()
        if cache_key in self.last_sent_cache:
            if now - self.last_sent_cache[cache_key] < self.debounce_seconds:
                return {"success": False, "reason": "Debounced (recently notified)"}
        
        self.last_sent_cache[cache_key] = now

        # Compose professional notification message
        timestamp = details.get("timestamp", time.strftime("%H:%M:%S"))
        location = details.get("location", "Corridor Gate A1 (Cam-01)")
        speed = details.get("speed_kmh", 0)
        speed_limit = details.get("speed_limit", 50)
        
        if "Accident" in violation_type:
            msg = (
                f"🚨 [ITMS CRITICAL ACCIDENT ALERT]\n"
                f"Location: {location}\n"
                f"Severity: HIGH COLLISION\n"
                f"Time: {timestamp}\n"
                f"Immediate emergency dispatch requested."
            )
            return self.send_sms(phone, msg, module="Accident Detection", severity="Critical")
            
        elif "Overspeed" in violation_type:
            msg = (
                f"⚡ [ITMS OVERSPEED VIOLATION]\n"
                f"Plate: {plate}\n"
                f"Speed: {speed:.1f} km/h (Limit: {speed_limit} km/h)\n"
                f"Location: {location}\n"
                f"Time: {timestamp}"
            )
            return self.send_sms(phone, msg, module="Speeding + ANPR", severity="High")
            
        elif "Helmet" in violation_type:
            msg = (
                f"🪖 [ITMS HELMET INFRACTION]\n"
                f"Rider without Helmet detected!\n"
                f"Plate: {plate}\n"
                f"Location: {location}\n"
                f"Time: {timestamp}"
            )
            return self.send_sms(phone, msg, module="Helmet Violation", severity="Medium")
        
        return {"success": False, "reason": "Rule not triggered"}

# Singleton Service Instance
textbee_service = TextBeeService()
