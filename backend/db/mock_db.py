"""
Mock Database & Analytics Engine for ITMS
Manages historical logs, hourly counts, violation records, officer directory, and system telemetry.
"""
import time
import json
import os
from datetime import datetime, timedelta
import random

class MockDatabase:
    def __init__(self):
        self.violations = []
        self.anpr_records = []
        self.alert_logs = []
        self.officers = [
            {"id": "OFF-101", "name": "Officer J. Smith", "phone": "+92 300 1234521", "role": "Patrol Unit A4", "status": "Active"},
            {"id": "OFF-102", "name": "Officer K. Ali", "phone": "+92 321 9876543", "role": "Highway Patrol", "status": "Active"},
            {"id": "OFF-103", "name": "HQ Dispatch Control", "phone": "+92 333 5550000", "role": "Traffic Command HQ", "status": "Active"},
        ]
        self._seed_initial_data()

    def _seed_initial_data(self):
        """Seed realistic historical traffic data for dashboard analytics."""
        base_time = datetime.now() - timedelta(hours=8)
        
        sample_plates = ["ICT-LE-492", "LEA-18-921", "KHI-BG-304", "ISB-AZ-772", "LHR-99-123", "PES-44-880", "RWP-12-555"]
        colors = ["White", "Black", "Silver", "Red", "Blue", "Grey"]
        makes = ["Toyota Corolla", "Honda Civic", "Suzuki Alto", "KIA Sportage", "Hyundai Elantra", "Yamaha YBR"]
        
        # Seed 15 historical violations
        for i in range(15):
            t = base_time + timedelta(minutes=i * 28 + random.randint(1, 10))
            v_type = random.choice(["Overspeeding", "Helmet Violation", "Accident / Hazard", "Overspeeding + ANPR", "Helmet + ANPR"])
            speed = round(random.uniform(62.0, 94.5), 1) if "Overspeed" in v_type else round(random.uniform(35.0, 48.0), 1)
            plate = random.choice(sample_plates)
            
            self.violations.append({
                "id": f"VIO-{1000 + i}",
                "timestamp": t.strftime("%Y-%m-%d %H:%M:%S"),
                "time_display": t.strftime("%H:%M:%S"),
                "type": v_type,
                "severity": "High" if "Accident" in v_type or speed > 80 else ("Medium" if "Helmet" in v_type else "Low"),
                "speed_kmh": speed,
                "speed_limit": 50.0,
                "plate_number": plate,
                "vehicle_class": "Motorcycle" if "Helmet" in v_type else random.choice(["Sedan", "SUV", "Truck"]),
                "vehicle_desc": f"{random.choice(colors)} {random.choice(makes)}",
                "location": f"Corridor Gate {random.choice(['A1', 'A4', 'B2', 'Cam-01'])}",
                "status": random.choice(["Dispatched", "Ticket Generated", "Pending Review"]),
                "crop_image": f"/static/crops/sample_plate_{i % 5 + 1}.jpg",
                "officer_notified": True
            })

            # Seed ANPR records
            self.anpr_records.append({
                "id": f"PLT-{5000 + i}",
                "timestamp": t.strftime("%Y-%m-%d %H:%M:%S"),
                "plate_text": plate,
                "confidence": round(random.uniform(0.88, 0.99), 3),
                "vehicle_type": random.choice(["Car", "Bus", "Motorcycle", "Truck"]),
                "color": random.choice(colors),
                "make_model": random.choice(makes),
                "flagged": "Overspeed" in v_type or "Helmet" in v_type
            })

        # Seed Alert / SMS Dispatch Logs
        for i in range(8):
            t = base_time + timedelta(minutes=i * 50 + 5)
            self.alert_logs.append({
                "id": f"SMS-{900 + i}",
                "timestamp": t.strftime("%H:%M:%S"),
                "module": random.choice(["Accident Detection", "Speeding + ANPR", "Helmet Violation"]),
                "severity": random.choice(["Critical", "High", "Medium"]),
                "recipient_name": self.officers[i % len(self.officers)]["name"],
                "recipient_phone": self.officers[i % len(self.officers)]["phone"],
                "message": f"[ALERT] Infraction logged at Corridor Cam-01. Plate: {sample_plates[i % len(sample_plates)]}",
                "status": "Delivered" if i != 6 else "Pending",
                "response_code": 200 if i != 6 else 102
            })

    def get_dashboard_metrics(self):
        """Calculates real-time aggregation metrics for the main executive overview."""
        total_violations = len(self.violations)
        overspeed_count = sum(1 for v in self.violations if "Overspeed" in v["type"])
        helmet_count = sum(1 for v in self.violations if "Helmet" in v["type"])
        accident_count = sum(1 for v in self.violations if "Accident" in v["type"])
        
        # Inflow / Outflow counts
        inbound = 1420 + len(self.anpr_records) * 35
        outbound = 1380 + len(self.anpr_records) * 32
        
        # 12-Hour traffic flow distribution
        hours = [(datetime.now() - timedelta(hours=11 - i)).strftime("%H:00") for i in range(12)]
        flow_data = [random.randint(90, 240) for _ in range(12)]
        speed_data = [round(random.uniform(42.0, 52.5), 1) for _ in range(12)]
        
        return {
            "summary": {
                "inbound_count": inbound,
                "outbound_count": outbound,
                "total_vehicles": inbound + outbound,
                "average_speed_kmh": 46.4,
                "total_violations": total_violations,
                "overspeed_count": overspeed_count,
                "helmet_count": helmet_count,
                "accident_count": accident_count,
                "system_health": {
                    "gpu_device": "NVIDIA GeForce RTX 3050",
                    "vram_usage_mb": 1840,
                    "inference_fps": 58.2,
                    "status": "Online (CUDA FP16)"
                }
            },
            "charts": {
                "hourly_labels": hours,
                "hourly_inflow": flow_data,
                "hourly_avg_speed": speed_data,
                "violations_breakdown": {
                    "Overspeeding": overspeed_count,
                    "Helmet Violations": helmet_count,
                    "Accidents / Collisions": accident_count,
                    "Other Infractions": 2
                },
                "vehicle_classes": {
                    "Cars / Sedans": 58,
                    "Motorcycles": 26,
                    "Buses / Vans": 9,
                    "Heavy Trucks": 7
                }
            },
            "recent_violations": self.violations[-8:],
            "officers": self.officers,
            "recent_sms_logs": self.alert_logs[-6:]
        }

    def add_violation(self, violation_data):
        """Records a new real-time violation event."""
        v_id = f"VIO-{1000 + len(self.violations)}"
        now_dt = datetime.now()
        record = {
            "id": v_id,
            "timestamp": now_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "time_display": now_dt.strftime("%H:%M:%S"),
            **violation_data
        }
        self.violations.insert(0, record)
        return record

    def add_anpr_read(self, anpr_data):
        """Records a plate read event."""
        p_id = f"PLT-{5000 + len(self.anpr_records)}"
        record = {
            "id": p_id,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            **anpr_data
        }
        self.anpr_records.insert(0, record)
        return record

    def add_sms_log(self, sms_data):
        """Logs a TextBee SMS dispatch record."""
        s_id = f"SMS-{900 + len(self.alert_logs)}"
        record = {
            "id": s_id,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            **sms_data
        }
        self.alert_logs.insert(0, record)
        return record

# Singleton Database Instance
db = MockDatabase()
