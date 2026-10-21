# AIRWAVE AI — The Future of Touchless Music Creation
### An Advanced AI Air Piano, Gesture Theremin & MotionScore Studio

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![MediaPipe Tasks](https://img.shields.io/badge/MediaPipe-1.1.0-brightgreen.svg)](https://developers.google.com/mediapipe)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.143-teal.svg)](https://fastapi.tiangolo.com)
[![Pytest](https://img.shields.io/badge/tests-27%20passed-success.svg)](https://docs.pytest.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)

---

## 1. Project Vision

**AIRWAVE AI** is a real-time, camera-controlled touchless musical instrument and digital audio studio. By combining computer vision, 21-point hand landmark tracking, digital signal processing (DSP), kinetic motion analysis, and artificial intelligence, AIRWAVE AI enables users to perform music freely in mid-air.

It moves beyond basic gesture demos into a full-fledged acoustic laboratory:
- **Polyphonic Virtual Air Piano:** Optical fingertip-to-pitch mapping with velocity dynamics, multi-octave scales, and visual key depression.
- **Continuous Gesture Theremin:** Portamento glides across pitch and amplitude with waveform switching, vibrato, and deadzone muting.
- **Advanced Gesture Engine:** 7 expressive gestures (Open Palm, Closed Fist, Index Pointing, Peace/Two-Finger, Pinch, Rotation, Spread) with temporal debounce and cooldowns.
- **MotionScore AI:** Converts physical kinematics (speed, acceleration, jerk, smoothness, hand distance) into real-time audio expression across 5 production presets.
- **AI Music Copilot:** Natural language pairing via Claude 3.5 Sonnet API, with an automatic offline deterministic music theory engine fallback.
- **Performance Recording & DAW Export:** Multi-event session recording, tempo-scaled playback, and instant export to high-resolution **16-bit 44.1kHz WAV** and **Standard MIDI (.mid)**.
- **VisionLab Research Dashboard:** Real-time FPS, latency, stability metrics, and empirical multi-class confusion matrix evaluation.
- **Accessibility & Learning Mode:** On-screen tutorials, interactive practice exercises with LCS note accuracy scoring, and full QWERTY keyboard fallback.

---

## 2. System Architecture

```
airwave-ai/
├── README.md                      # Complete project documentation
├── pyproject.toml                 # Packaging & pytest configuration
├── requirements.txt               # Dependencies
├── .env.example                   # Environment configuration template
├── .gitignore                     # Git ignore rules
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI server & async pipeline loop
│   ├── config.py                  # Settings & path management
│   ├── api/
│   │   ├── routes.py              # REST API endpoints (scales, copilot, recordings, exports)
│   │   └── websocket.py           # Real-time WebSocket broadcasting hub
│   ├── vision/
│   │   ├── camera.py              # Threaded OpenCV capture & synthetic fallback
│   │   ├── hand_tracker.py        # MediaPipe Tasks HandLandmarker & renderer
│   │   ├── landmarks.py           # 21 Landmark geometry & angle math
│   │   ├── smoothing.py           # One Euro Filter & LowPassFilter
│   │   └── calibration.py         # Spatial interaction boundaries & deadzones
│   ├── gestures/
│   │   ├── features.py            # 16-dimensional geometric feature extraction
│   │   ├── recognizer.py          # State machine with temporal debounce
│   │   ├── classifier.py          # NumPy k-NN classifier & confusion matrix
│   │   └── mappings.py            # Configurable gesture-to-action bindings
│   ├── audio/
│   │   ├── oscillators.py         # Phase-continuous Sine, Triangle, Saw, Square
│   │   ├── envelopes.py           # Sample-accurate ADSR envelope generator
│   │   ├── effects.py             # 1-pole low-pass filter, delay & stereo panner
│   │   ├── synthesizer.py         # Dual-engine master synthesizer & Pygame mixer
│   │   └── midi.py                # MIDI generator & Mido file exporter
│   ├── music/
│   │   ├── scales.py              # Scale definitions, quantization & layout
│   │   ├── chords.py              # Diatonic triads, 7ths & chord progressions
│   │   ├── melody.py              # Motif generator & practice scoring engine
│   │   └── motion_score.py        # Kinetic-to-musical intelligence & 5 presets
│   ├── recording/
│   │   ├── recorder.py            # Microsecond timestamped event recorder
│   │   ├── playback.py            # Real-time playback engine with tempo scaling
│   │   └── export.py              # 16-bit WAV and Standard MIDI exporter
│   ├── ai/
│   │   ├── schemas.py             # Pydantic structured response contracts
│   │   ├── claude_client.py       # Secure Anthropic Claude API client
│   │   └── music_copilot.py       # Unified Copilot (Claude + offline engine)
│   ├── storage/
│   │   ├── database.py            # SQLite schema initialization
│   │   └── repositories.py        # CRUD repositories for recordings & calibration
│   └── diagnostics/
│       ├── metrics.py             # Real-time FPS, latency & jitter telemetry
│       └── evaluation.py          # VisionLab quantitative benchmark runner
├── frontend/                      # AIRWAVE AI Studio Modern Web Interface
│   ├── index.html                 # 10 View Studio interface
│   ├── css/
│   │   ├── theme.css              # Dark graphite & electric neon design tokens
│   │   ├── components.css         # UI components, badges, buttons, cards
│   │   └── studio.css             # Viewport HUD, keyboard & theremin canvas
│   └── js/
│       ├── audio_engine.js        # Client Web Audio API polyphonic synthesizer
│       └── app.js                 # WebSocket client, UI controller & sync
├── tests/                         # Automated Pytest Suite (27 tests)
│   ├── test_music_theory.py       # Pitch, scales, quantization, chords, motifs
│   ├── test_audio_events.py       # Oscillators, envelopes, filters, synthesizer
│   ├── test_gestures.py           # Feature vectors, debounce, recognizer, ML
│   ├── test_recording.py          # Session capture, WAV export, MIDI export, CRUD
│   └── test_api.py                # REST endpoints, copilot fallback, calibration
├── scripts/                       # CLI Utilities
│   ├── setup_environment.py       # Model bundle download & environment verification
│   ├── run_diagnostics.py         # Hardware & subsystem health check
│   ├── evaluate_gestures.py       # Quantitative benchmark & confusion matrix
│   └── train_gesture_model.py     # Train k-NN classifier on recorded samples
└── docs/                          # Documentation
    ├── architecture.md            # Technical specification & pipeline diagram
    ├── testing.md                 # Test plan & verification report
    └── user_guide.md              # User manual & gesture quick reference
```

---

## 3. Technology Stack

- **Language:** Python 3.11.9
- **Computer Vision:** OpenCV 4.x (`opencv-python`)
- **Hand Landmark Tracking:** MediaPipe 1.1.0 (`mediapipe.tasks.python.vision.HandLandmarker`)
- **DSP & Synthesis:** NumPy 2.x, SciPy, Pygame Mixer 2.6.1, Web Audio API
- **MIDI Processing:** Mido 1.3.3
- **Machine Learning:** Pure NumPy $k$-NN Classifier & Template Matcher
- **AI Integration:** Anthropic Claude API SDK (`anthropic`) with secure server-side env vars
- **Web Backend:** FastAPI 0.143, Uvicorn, WebSockets
- **Database:** SQLite 3 with WAL journal mode
- **Testing:** Pytest 9.1 (`27 passed`)

---

## 4. Installation & Setup

### Windows Installation (Recommended)

1. **Verify Python 3.11:**
   ```powershell
   python --version
   ```

2. **Navigate to the Project Directory:**
   ```powershell
   cd C:\Users\khime\.gemini\antigravity\scratch\airwave-ai
   ```

3. **Activate the Virtual Environment:**
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```

4. **Install Dependencies (if not already installed):**
   ```powershell
   pip install -r requirements.txt
   ```

5. **Verify Subsystems & Download Models:**
   ```powershell
   python scripts/setup_environment.py
   python scripts/run_diagnostics.py
   ```

### Linux & macOS Installation

```bash
cd airwave-ai
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python scripts/setup_environment.py
python scripts/run_diagnostics.py
```

---

## 5. Running the Application

Launch the studio using Uvicorn:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or directly via Python:
```powershell
python -c "import uvicorn; uvicorn.run('app.main:app', host='127.0.0.1', port=8000)"
```

Open your web browser and go to:
**`http://localhost:8000`**

---

## 6. Verification & Automated Testing

Run the automated test suite:

```powershell
pytest -v
```

All **27 test cases** pass cleanly:
```
tests/test_api.py::test_status_endpoint PASSED                           [  3%]
tests/test_api.py::test_scales_endpoint PASSED                           [  7%]
tests/test_api.py::test_progressions_endpoint PASSED                     [ 11%]
tests/test_api.py::test_copilot_local_fallback PASSED                    [ 14%]
tests/test_api.py::test_exercises_and_scoring_api PASSED                 [ 18%]
tests/test_api.py::test_calibration_api PASSED                           [ 22%]
tests/test_api.py::test_motionscore_presets_endpoint PASSED              [ 25%]
tests/test_api.py::test_visionlab_evaluate_endpoint PASSED               [ 29%]
tests/test_audio_events.py::test_oscillator_waveforms PASSED             [ 33%]
tests/test_audio_events.py::test_adsr_envelope PASSED                    [ 37%]
tests/test_audio_events.py::test_dsp_low_pass_filter PASSED              [ 40%]
tests/test_audio_events.py::test_stereo_panning PASSED                   [ 44%]
tests/test_audio_events.py::test_audio_synthesizer_polyphony_and_theremin PASSED [ 48%]
tests/test_gestures.py::test_feature_extraction PASSED                   [ 51%]
tests/test_gestures.py::test_gesture_recognition_fist_and_open PASSED    [ 55%]
tests/test_gestures.py::test_gesture_debounce PASSED                     [ 59%]
tests/test_gestures.py::test_ml_classifier_training_and_evaluation PASSED [ 62%]
tests/test_music_theory.py::test_pitch_conversions PASSED                [ 66%]
tests/test_music_theory.py::test_note_metadata PASSED                    [ 70%]
tests/test_music_theory.py::test_scale_generation PASSED                 [ 74%]
tests/test_music_theory.py::test_scale_quantization PASSED               [ 77%]
tests/test_music_theory.py::test_keyboard_layout PASSED                  [ 81%]
tests/test_music_theory.py::test_chords_and_progressions PASSED          [ 85%]
tests/test_music_theory.py::test_melody_and_exercise_scoring PASSED      [ 88%]
tests/test_recording.py::test_session_recorder_workflow PASSED           [ 92%]
tests/test_recording.py::test_wav_and_midi_export PASSED                 [ 96%]
tests/test_recording.py::test_recording_repository_crud PASSED           [100%]
============================= 27 passed in 5.84s ==============================
```

Run quantitative VisionLab benchmark via CLI:
```powershell
python scripts/evaluate_gestures.py
```

---

## 7. AI Music Copilot Configuration

The AI Music Copilot requires an optional Anthropic API key to unlock Claude 3.5 Sonnet:

1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Set your key in `.env`:
   ```ini
   ANTHROPIC_API_KEY=your_actual_anthropic_api_key_here
   ```
3. **Offline Fallback Guarantee:** If no API key is supplied, the local deterministic music theory engine activates automatically. It generates scales, chord progressions, and melodic motifs without requiring external network connectivity.

---

## 8. Definition of Done Compliance Checklist

- [x] Launches cleanly via standard Uvicorn/Python commands.
- [x] Real-time camera initialization, graceful fallback, and thread-safe shutdown.
- [x] 21-landmark tracking with One Euro Filter coordinate smoothing.
- [x] Functional Virtual Air Piano with pitch mapping and debounce.
- [x] Continuous Gesture Theremin with click-free portamento.
- [x] Meaningful gesture recognition affecting instrument actions.
- [x] MotionScore AI processing real kinetics across 5 presets.
- [x] Performance recording, timeline replay, WAV export, and MIDI export.
- [x] AI Copilot with Claude API and offline deterministic fallback.
- [x] Persistent SQLite database for sessions and calibration.
- [x] VisionLab research dashboard with measured confusion matrix.
- [x] Full automated test suite (27/27 passed).
- [x] Zero nonfunctional buttons, fake responses, or mock placeholders.
