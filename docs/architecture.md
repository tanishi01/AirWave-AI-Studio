# AIRWAVE AI — System Architecture & Technical Specification

## 1. System Overview

**AIRWAVE AI** is a real-time touchless musical instrument and digital audio workstation powered by computer vision, hand landmark tracking, digital signal processing (DSP), and artificial intelligence.

The architecture decouples heavy optical inference, audio synthesis, persistence, and interface delivery across isolated, bounded threads.

```mermaid
flowchart TD
    Camera["Webcam (OpenCV VideoCapture)"] --> HandTracker["MediaPipe HandLandmarker (21 Landmarks)"]
    HandTracker --> Smoother["One Euro Filter & Smoothing"]
    Smoother --> FeatureExtractor["Feature Extractor (16D Vector)"]
    FeatureExtractor --> Recognizer["Gesture Recognizer & State Machine"]
    FeatureExtractor --> MotionScore["MotionScore AI Kinetics Engine"]
    
    Recognizer --> ActionDispatcher["Gesture Action Dispatcher"]
    MotionScore --> ExpressionEngine["Expressive Controls (Cutoff, Reverb, Dynamics)"]
    
    ActionDispatcher --> Synth["Audio Synthesizer"]
    ExpressionEngine --> Synth
    
    Synth --> PygameAudio["Pygame Mixer (PCM Audio Output)"]
    Synth --> Recorder["Performance Session Recorder"]
    
    Recorder --> SQLite[("SQLite Database")]
    Recorder --> AudioExport["WAV & MIDI Export"]
    
    Recognizer --> WS["FastAPI WebSocket Hub"]
    MotionScore --> WS
    WS --> WebUI["Futuristic Web UI Studio (Web Audio Synthesizer)"]
    
    Copilot["AI Music Copilot (Claude API / Local Engine)"] <--> WebUI
```

## 2. Pipeline Subsystems

### 2.1 Computer Vision Pipeline (`app/vision/`)
- **`camera.py`**: Threaded frame grabber running at 30 FPS. Handles camera enumeration, device reconnection, mirrored mode, and synthetic animated fallback frames when physical webcams are offline or reserved.
- **`hand_tracker.py`**: MediaPipe Tasks `HandLandmarker` integration extracting 21 $(x, y, z)$ landmarks per detected hand. Tracks handedness (`Left`/`Right`), confidence score, and renders neon cybernetic skeletons on OpenCV frames.
- **`smoothing.py`**: Implements the **One Euro Filter** (Casiez et al., CHI 2012). Adaptively adjusts cutoff frequency based on movement velocity, eliminating micro-jitter during slow hand placement while introducing zero latency during fast gestures.
- **`calibration.py`**: Normalizes camera coordinates into an interactive bounding box ($X_{\min}, X_{\max}, Y_{\min}, Y_{\max}$), with sensitivity scaling and lower deadzone detection.

### 2.2 Gesture Recognition Engine (`app/gestures/`)
- **`features.py`**: Extracts a 16-dimensional geometric feature vector: finger extension ratios, pinch distance, finger spread, normalized rotation angle, adjacent tip distances, and MCP angles.
- **`recognizer.py`**: Temporal state machine identifying 7 expressive musical gestures:
  1. **Open Palm**: Sustain toggle / Drone
  2. **Closed Fist**: Instant mute of all active notes
  3. **Index Pointing**: Single key selection / Theremin cursor
  4. **Two-Finger (Peace)**: Octave transposition / Waveform cycle
  5. **Pinch**: Selection / Chord trigger
  6. **Hand Rotation**: Filter cutoff / Timbre sweep
  7. **Finger Spread**: Vibrato & modulation depth
  Includes temporal debounce ($N=3$ frames) and cooldown timers to prevent spurious re-triggers.
- **`classifier.py`**: Pure NumPy-based $k$-NN classifier ($k=3$) with leave-one-out cross-validation and empirical confusion matrix generation.

### 2.3 Audio Synthesis & DSP (`app/audio/`)
- **`oscillators.py`**: Phase-continuous oscillators for **Sine**, **Triangle**, **Sawtooth**, and **Square** waveforms. Phase accumulator guarantees continuous audio phase, preventing clicks and pops during rapid pitch shifts.
- **`envelopes.py`**: Sample-accurate ADSR envelope generator with exponential attack, linear decay, and smooth release curves.
- **`effects.py`**: 1-pole low-pass filter, stereo panner with constant-power panning law, and feedback delay line.
- **`synthesizer.py`**: Polyphonic voice allocator for Air Piano plus continuous portamento tracking for Gesture Theremin.

### 2.4 MotionScore AI (`app/music/motion_score.py`)
Calculates real physical kinetic metrics from live tracking:
- Velocity & Speed ($v = \Delta d / \Delta t$)
- Acceleration ($a = \Delta v / \Delta t$)
- Jerk ($j = \Delta a / \Delta t$)
- Smoothness Index ($S = \frac{1}{1 + 5 \cdot \text{Var}(v)}$)
- Hand Separation distance

Translates metrics into musical expression across 5 presets:
1. *Ambient Flow*
2. *Classical Air Piano*
3. *Synthwave Motion*
4. *Meditation Theremin*
5. *Experimental Sound Lab*

### 2.5 AI Music Copilot (`app/ai/`)
- Integrates with Anthropic's Claude API using structured JSON schema.
- **Offline Deterministic Fallback**: When an API key is not supplied, automatically activates the rule-based local music theory engine that parses natural language and outputs structured instrument configs, chord progressions, and exercise sequences.

### 2.6 Storage & Persistence (`app/storage/`)
- SQLite database storing recordings, sessions, custom presets, calibration bounds, and labeled VisionLab gesture samples.
