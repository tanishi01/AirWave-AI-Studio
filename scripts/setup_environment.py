"""AIRWAVE AI - Environment & Model Setup Script

Ensures directories, models, and dependencies are correctly initialized.
"""

import sys
import os
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
RECORDINGS_DIR = BASE_DIR / "recordings"

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
MODEL_TARGET = MODELS_DIR / "hand_landmarker.task"


def setup():
    print("[AIRWAVE AI] Verifying environment directories...")
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)

    if not MODEL_TARGET.exists():
        print(f"[AIRWAVE AI] Downloading MediaPipe hand landmarker model bundle...")
        urllib.request.urlretrieve(MODEL_URL, str(MODEL_TARGET))
        print(f"[AIRWAVE AI] Model downloaded: {MODEL_TARGET.stat().st_size} bytes.")
    else:
        print(f"[AIRWAVE AI] Model bundle already present at {MODEL_TARGET}.")

    print("[AIRWAVE AI] Setup verified successfully!")


if __name__ == "__main__":
    setup()
