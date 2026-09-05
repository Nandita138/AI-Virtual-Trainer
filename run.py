#!/usr/bin/env python
"""
Quick start script for Exercise Detection API with Live Pose Detection
"""

import subprocess
import sys
import os
from pathlib import Path

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("\n" + "="*60)
    print("Exercise Detection API - Live Pose Detection")
    print("="*60 + "\n")
    
    # Check if running from correct directory
    if not Path("app/main.py").exists():
        print("Error: Run this script from the project root directory")
        sys.exit(1)
    
    # Check dependencies
    print("Checking dependencies...")
    try:
        import fastapi
        import uvicorn
        import cv2
        import numpy
        print("All required dependencies found\n")
    except ImportError as e:
        print(f"Missing dependency: {e}")
        print("   Run: pip install -r requirements.txt")
        sys.exit(1)
    
    # Start server
    print("Starting Exercise Detection API...")
    print("Server is available at:")
    print("  -> http://127.0.0.1:8000")
    print("  -> http://localhost:8000\n")
    print("Press Ctrl+C to stop the server\n")
    
    try:
        subprocess.run(
            [sys.executable, "-m", "uvicorn", "app.main:app", 
             "--reload", "--host", "127.0.0.1", "--port", "8000"],
            check=False
        )
    except KeyboardInterrupt:
        print("\n\nServer stopped")
        sys.exit(0)

if __name__ == "__main__":
    main()

