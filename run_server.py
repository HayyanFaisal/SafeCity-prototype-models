"""
Sentinel ITMS Command Center - Main Entrypoint
Run this script to start the unified FastAPI server and web dashboard.
"""
import uvicorn
import os
import sys

if __name__ == "__main__":
    print("=" * 60)
    print("Starting Sentinel AI - Unified Traffic Management Suite")
    print("Target Device: NVIDIA RTX 3050 (CUDA Half-Precision) / CPU fallback")
    print("Serving Web Dashboard on: http://localhost:8000")
    print("=" * 60)
    uvicorn.run("backend.app:app", host="0.0.0.0", port=8000, reload=True)
