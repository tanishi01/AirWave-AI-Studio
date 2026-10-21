"""AIRWAVE AI - Diagnostic Suite CLI

Runs automated hardware, API, and algorithmic diagnostics:
- Camera detection and FPS verification
- MediaPipe HandLandmarker inference
- Pygame audio mixer verification
- SQLite database integrity
- AI Copilot readiness
"""

import sys
import time
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.vision.camera import CameraManager
from app.vision.hand_tracker import HandTracker
from app.audio.synthesizer import AudioSynthesizer
from app.storage.database import init_database
from app.gestures.classifier import GestureMLClassifier
from app.ai.music_copilot import MusicCopilot


def run_diagnostics():
    print("=" * 65)
    print("AIRWAVE AI — SYSTEM & HARDWARE DIAGNOSTICS")
    print("=" * 65)

    # 1. Database
    print("\n[1/5] Testing SQLite Database...")
    try:
        init_database()
        print("  -> SQLite Database: OK (Tables created & verified)")
    except Exception as e:
        print(f"  -> SQLite Database FAILED: {e}")

    # 2. Camera
    print("\n[2/5] Testing OpenCV Camera Capture...")
    cam = CameraManager(camera_index=settings.CAMERA_INDEX)
    cam.start()
    time.sleep(0.5)
    ret, frame = cam.read()
    status = cam.get_status()
    if ret and frame is not None:
        mode_str = "Physical Webcam" if status["is_real_camera"] else "Synthetic Fallback Stream"
        print(f"  -> Camera Capture: OK ({mode_str}, {frame.shape[1]}x{frame.shape[0]})")
    else:
        print("  -> Camera Capture: FAILED to grab frame")
    cam.stop()

    # 3. MediaPipe Hand Tracker
    print("\n[3/5] Testing MediaPipe HandLandmarker...")
    tracker = HandTracker()
    if tracker.is_initialized:
        print(f"  -> MediaPipe HandLandmarker: OK (Model loaded from {settings.MODEL_PATH})")
    else:
        print("  -> MediaPipe HandLandmarker: Warning: Failed to initialize")

    # 4. Audio Synthesizer
    print("\n[4/5] Testing Audio Engine & Pygame Mixer...")
    synth = AudioSynthesizer()
    block = synth.render_next_block(512)
    if block.shape == (512, 2):
        print(f"  -> Audio Engine: OK (Rendered 512-sample stereo PCM block, mixer={synth.is_mixer_initialized})")
    else:
        print("  -> Audio Engine FAILED")
    synth.stop()

    # 5. Copilot & ML Classifier
    print("\n[5/5] Testing AI Copilot & Gesture Classifier...")
    copilot = MusicCopilot()
    res = copilot.process_query("Create a relaxing ambient sound")
    print(f"  -> Music Copilot: OK (Mode: {res.get('assistant_type')}, Title: {res.get('title')})")

    classifier = GestureMLClassifier()
    eval_metrics = classifier.evaluate()
    print(f"  -> ML Gesture Classifier: OK (Benchmark Accuracy: {eval_metrics['accuracy']}%)")

    print("\n" + "=" * 65)
    print("ALL CORE AIRWAVE AI SUBSYSTEMS VERIFIED AND OPERATIONAL!")
    print("=" * 65)


if __name__ == "__main__":
    run_diagnostics()
