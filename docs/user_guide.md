# AIRWAVE AI — User Guide & Studio Manual

Welcome to **AIRWAVE AI — The Future of Touchless Music Creation**. This manual guides you through operating your virtual air instruments, configuring gestures, recording performances, and collaborating with the AI Music Copilot.

---

## 1. Quick Start

### 1.1 First Launch
1. Open your browser and navigate to `http://localhost:8000`.
2. On the **Welcome and Setup** screen, click **Launch Live Studio**.
3. Allow camera permissions when prompted. The application initializes your webcam and starts the low-latency audio engine.
4. Position yourself **1.5 to 2.5 feet (45–75 cm)** in front of your camera, in a well-lit environment.

### 1.2 Hand Position Basics
- Keep your hand upright with palm facing towards the camera.
- Extend your **index finger** to control pitch.
- Watch the live camera viewfinder: you will see real-time 21-landmark tracking with glowing neon cyan joints and magenta fingertip indicators.

---

## 2. Instrument Modes

### 2.1 Virtual Air Piano
- **Pitch Control:** Move your primary index fingertip horizontally across the virtual keyboard.
- **Velocity / Expression:** Move your hand downwards or increase kinetic speed to trigger notes with higher velocity dynamics.
- **Visual Feedback:** Active keys illuminate with bright cyan (white keys) or magenta (black keys) glow.
- **Polyphony:** The synthesizer supports multi-voice polyphony with click-free ADSR envelopes.
- **Keyboard Fallback (Accessibility):** If you don't have a camera or prefer physical keys, use your computer keyboard:
  - White keys: `A`, `S`, `D`, `F`, `G`, `H`, `J`, `K`, `L`
  - Black keys: `W`, `E`, `T`, `Y`, `U`, `O`

### 2.2 Gesture Theremin
- **Pitch Control:** Horizontal hand position smoothly glides the oscillator frequency from **110 Hz up to 1800 Hz** across a 4-octave sweep.
- **Volume / Amplitude:** Raise your hand vertically to increase volume; lower your hand to soften the volume.
- **Mute Zone:** Pull your hand down near the bottom of the frame (deadzone) to silence the instrument instantly.
- **Waveform Selection:** Choose between **Sine** (pure ethereal tone), **Triangle** (warm flute), **Sawtooth** (rich brass/lead), or **Square** (vintage chiptune/clarinet).
- **Vibrato:** Spread your fingers apart to inject expressive pitch vibrato.

---

## 3. Core Gesture Reference

The gesture engine uses landmark geometry and temporal debouncing to prevent accidental triggers.

| Gesture | Pose Description | Air Piano Action | Theremin Action |
| :--- | :--- | :--- | :--- |
| **Index Pointing** | Only index extended; other fingers curled | Precise single-key trigger | Precise pitch cursor |
| **Open Palm** | All five fingers extended flat | Sustain pedal toggle (notes ring out) | Continuous harmonic drone |
| **Closed Fist** | All fingers curled tightly into palm | **Instant Mute** (silences all notes) | **Instant Mute** |
| **Two Fingers (Peace)** | Index & Middle fingers extended up | Octave transposition (+1 octave) | Cycle waveform (Sine → Tri → Saw → Sqr) |
| **Pinch** | Thumb tip touches Index tip | Trigger triad chord / selection | Quantize scale toggle |
| **Hand Rotation** | Hand tilted sideways (> 45°) | Dynamic filter cutoff sweep | Dynamic filter resonance sweep |
| **Finger Spread** | Wide separation between all fingertips | Vibrato modulation depth | Vibrato intensity |

---

## 4. MotionScore AI — Kinetic Intelligence

MotionScore AI analyzes the physical kinematics of your performance in real time:
- **Kinetic Speed:** Measures hand velocity ($\Delta d / \Delta t$).
- **Smoothness:** Inverse variance of speed. Rewards steady, deliberate motion.
- **Kinetic Acceleration & Jerk:** Rapid changes in movement trigger expressive accents.
- **Hand Distance:** In two-hand mode, distance between hands modulates stereo width and space.

### 5 Built-in Kinetic Presets
1. **Ambient Flow:** Low speeds produce long reverb decays; wide finger spread opens sweeping filter cuts.
2. **Classical Air Piano:** Downward velocity directly modulates note velocity dynamics ($pp$ to $ff$).
3. **Synthwave Motion:** Fast movements accelerate arpeggiator rates; hand tilt injects analog detune drift.
4. **Meditation Theremin:** Ultra-smooth portamento glides with binaural beat panning.
5. **Experimental Sound Lab:** Sudden jerk gestures trigger ring-modulation bursts.

---

## 5. AI Music Copilot

The AI Music Copilot pairs with you as a composer and sound design partner:
- **Prompt Examples:**
  - *"Create a relaxing ambient sound in D major."*
  - *"Make the theremin sound darker and more mysterious."*
  - *"Suggest a chord progression in A minor."*
  - *"Help me practice beginner scales."*
- **One-Click Application:** Click **Apply Preset to Studio** on any copilot recommendation to automatically configure scales, waveforms, filter cutoffs, and tempos.
- **Dual Engine:** If an `ANTHROPIC_API_KEY` is provided, queries Claude 3.5 Sonnet. Otherwise, seamlessly runs the local deterministic music theory engine.

---

## 6. Recording, Playback & Export

1. Click **START RECORDING** in the Studio master controls.
2. Play your performance using mid-air gestures or keyboard fallback.
3. Click **STOP RECORDING**.
4. Navigate to the **Recordings** view to:
   - Replay the performance.
   - **Download WAV:** High-resolution uncompressed 44.1kHz 16-bit stereo audio file.
   - **Download MIDI:** Standard MIDI file (`.mid`) compatible with any DAW (Ableton, FL Studio, Logic, Reaper).

---

## 7. VisionLab — Research & Evaluation

Navigate to the **VisionLab** tab to view quantitative system telemetry:
- Hand detection success rate (%)
- Camera FPS and processing latency (ms)
- Landmark stability index (%)
- **Quantitative Benchmark:** Click **Run Quantitative Evaluation** to execute a cross-validation benchmark on the $k$-NN gesture classifier and view the multi-class confusion matrix.
