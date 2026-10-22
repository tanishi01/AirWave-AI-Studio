/**
 * AIRWAVE AI - Studio Application Controller
 * 
 * Manages WebSocket streams, instrument views, keyboard visualizers,
 * theremin canvas, AI sample playback, recording timeline, and VisionLab diagnostics.
 */

// Application State
const state = {
  currentView: "view-welcome",
  instrumentMode: "piano",
  rootKey: "C",
  scaleType: "major",
  activeMidiNote: null,
  activeThereminFreq: 440,
  activeThereminAmp: 0,
  recognizedGesture: "neutral",
  isMuted: false,
  isRecording: false,
  recordingStartTime: 0,
  recordingEvents: [],
  keyboardLayout: [],
  previewMidiNote: null,
  calibration: { x_min: 0.1, x_max: 0.9, y_min: 0.15, y_max: 0.85, sensitivity: 1.0, deadzone_bottom: 0.88, mirrored: true },
  socket: null,
  reconnectTimer: null,
};

// Keyboard Fallback Mapping (QWERTY keys to MIDI notes)
const KEYBOARD_MAP = {
  "a": 60, "w": 61, "s": 62, "e": 63, "d": 64, "f": 65, "t": 66,
  "g": 67, "y": 68, "h": 69, "u": 70, "j": 71, "k": 72, "o": 73, "l": 74
};
const activeKeysPressed = new Set();

// Initialize Studio on DOM Ready
document.addEventListener("DOMContentLoaded", () => {
  setupNavigation();
  setupKeyboardFallback();
  setupAudioControls();
  setupRecordingControls();
  setupCalibrationControls();
  loadKeyboardLayout();
  loadRecordingsList();
  loadCalibrationData();
  initThereminVisualizer();
  setupThereminInteractions();
  connectWebSocket();
});

// --- View Navigation (10 Views) ---

function setupNavigation() {
  const navItems = document.querySelectorAll(".nav-item");
  navItems.forEach((btn) => {
    btn.addEventListener("click", () => {
      const viewId = btn.getAttribute("data-view");
      switchView(viewId);
      if (viewId === "view-settings") loadSettingsCameraStatus();
    });
  });

  const launchBtn = document.getElementById("btn-launch-studio");
  if (launchBtn) {
    launchBtn.addEventListener("click", () => {
      window.audioEngine.init();
      switchView("view-studio");
      window.reloadCameraStream();
    });
  }
}

function switchView(viewId) {
  const previousView = state.currentView;
  if (previousView !== viewId) {
    if (isAiSampleView(previousView)) window.stopAiSamples?.();

    const nextInstrument = getLiveInstrument(viewId);
    if (nextInstrument === "piano") stopLiveTheremin();
    else if (nextInstrument === "theremin") stopLivePiano();
    else if (nextInstrument === "studio") {
      if (state.instrumentMode === "piano") stopLiveTheremin();
      else stopLivePiano();
    } else {
      stopLivePiano();
      stopLiveTheremin();
    }
  }

  state.currentView = viewId;
  document.querySelectorAll(".nav-item").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-view") === viewId);
  });
  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.classList.toggle("active", sec.id === viewId);
  });

  // Mode synchronization
  if (viewId === "view-piano") {
    setInstrumentMode("piano");
  } else if (viewId === "view-theremin") {
    setInstrumentMode("theremin");
  }
}
window.switchView = switchView;

function isAiSampleView(viewId) {
  return viewId === "view-ai-samples";
}

function getLiveInstrument(viewId) {
  if (viewId === "view-piano") return "piano";
  if (viewId === "view-theremin") return "theremin";
  if (viewId === "view-studio") return "studio";
  return null;
}

function isLivePianoActive() {
  return state.currentView === "view-piano" ||
    (state.currentView === "view-studio" && state.instrumentMode === "piano");
}

function isLiveThereminActive() {
  return state.currentView === "view-theremin" ||
    (state.currentView === "view-studio" && state.instrumentMode === "theremin");
}

// Keep live input guarded at the sound boundary as well as at its event source.
// AI Samples intentionally call the shared audio engine from ai_samples.js.
function triggerLivePianoNote(midi, velocity) {
  if (!isLivePianoActive()) return false;
  window.audioEngine.noteOn(midi, velocity);
  return true;
}

function releaseLivePianoNote(midi) {
  if (!isLivePianoActive()) return false;
  window.audioEngine.noteOff(midi);
  return true;
}

function updateLiveTheremin(freq, amplitude, muted = false) {
  if (!isLiveThereminActive()) return false;
  window.audioEngine.updateTheremin(freq, amplitude, muted);
  return true;
}

function stopLivePiano() {
  if (window.audioEngine) window.audioEngine.allNotesOff();
  state.activeMidiNote = null;
  state.previewMidiNote = null;
  activeKeysPressed.clear();
  getLivePianoKeys().forEach((key) => key.classList.remove("active", "preview"));
}

function stopLiveTheremin() {
  thereminTargetAmp = 0;
  thereminCurrentAmp = 0;
  state.activeThereminAmp = 0;
  isHandTracked = false;
  isMouseDragging = false;
  if (window.audioEngine?.isInitialized) window.audioEngine.updateTheremin(thereminCurrentFreq, 0, true);
}

function setInstrumentMode(mode) {
  if (state.currentView === "view-studio" && state.instrumentMode !== mode) {
    if (mode === "piano") stopLiveTheremin();
    else stopLivePiano();
  }
  state.instrumentMode = mode;
  document.querySelectorAll(".btn-mode-toggle").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-mode") === mode);
  });

  // Dual surface switching in Live Studio
  const pianoContainer = document.getElementById("studio-piano-container");
  const thereminContainer = document.getElementById("studio-theremin-container");
  const surfaceTitle = document.getElementById("studio-surface-title");

  if (pianoContainer && thereminContainer) {
    if (mode === "piano") {
      pianoContainer.style.display = "block";
      thereminContainer.style.display = "none";
      if (surfaceTitle) surfaceTitle.textContent = "Virtual Air Piano (25-Key Expressive Surface)";
    } else if (mode === "theremin") {
      pianoContainer.style.display = "none";
      thereminContainer.style.display = "block";
      if (surfaceTitle) surfaceTitle.textContent = "Gesture Theremin (Continuous Ribbon Controller)";
    }
  }

  if (state.socket && state.socket.readyState === WebSocket.OPEN) {
    state.socket.send(JSON.stringify({ action: "set_instrument_mode", mode }));
  }
}
window.setInstrumentMode = setInstrumentMode;

// --- WebSocket Real-Time Stream ---

function connectWebSocket() {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const wsUrl = `${protocol}//${window.location.host}/ws/stream`;

  state.socket = new WebSocket(wsUrl);

  state.socket.onopen = () => {
    console.log("[WS] Connected to AIRWAVE AI Studio Server.");
    const statusDot = document.getElementById("connection-status-dot");
    if (statusDot) statusDot.className = "status-dot active";
    const statusText = document.getElementById("connection-status-text");
    if (statusText) statusText.textContent = "CONNECTED";
  };

  state.socket.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      if (msg.type === "frame_update") {
        handleFrameUpdate(msg);
      } else if (msg.type === "recording_stopped") {
        loadRecordingsList();
      }
    } catch (e) {
      console.error("[WS] Message parsing error:", e);
    }
  };

  state.socket.onclose = () => {
    console.warn("[WS] Disconnected. Reconnecting in 2 seconds...");
    const statusDot = document.getElementById("connection-status-dot");
    if (statusDot) statusDot.className = "status-dot warning";
    const statusText = document.getElementById("connection-status-text");
    if (statusText) statusText.textContent = "RECONNECTING";
    clearTimeout(state.reconnectTimer);
    state.reconnectTimer = setTimeout(connectWebSocket, 2000);
  };
}

// --- Camera Stream & Local WebRTC Fallback ---
let isUsingLocalWebcam = false;
let localVideoStream = null;

window.startLocalBrowserWebcam = async function() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 480 },
      audio: false
    });
    localVideoStream = stream;
    isUsingLocalWebcam = true;
    document.querySelectorAll(".camera-card").forEach((card) => {
      let videoEl = card.querySelector(".local-video-feed");
      const imgEl = card.querySelector(".camera-feed-img");
      if (imgEl) imgEl.style.display = "none";
      if (!videoEl) {
        videoEl = document.createElement("video");
        videoEl.className = "local-video-feed camera-img";
        videoEl.autoplay = true;
        videoEl.playsInline = true;
        videoEl.muted = true;
        card.prepend(videoEl);
      }
      videoEl.style.display = "block";
      videoEl.srcObject = stream;
    });
    console.log("[Camera] Local browser webcam active.");
  } catch (err) {
    alert("Could not access browser webcam: " + err.message + ". Please ensure camera permissions are allowed.");
  }
};

window.switchToServerStream = function() {
  isUsingLocalWebcam = false;
  if (localVideoStream) {
    localVideoStream.getTracks().forEach((track) => track.stop());
    localVideoStream = null;
  }
  document.querySelectorAll(".camera-card").forEach((card) => {
    const videoEl = card.querySelector(".local-video-feed");
    const imgEl = card.querySelector(".camera-feed-img");
    if (videoEl) videoEl.style.display = "none";
    if (imgEl) {
      imgEl.style.display = "block";
      imgEl.src = "/video_feed?t=" + Date.now();
    }
  });
  console.log("[Camera] Switched to server OpenCV stream.");
};

window.reloadCameraStream = async function() {
  if (window.showToast) window.showToast("Re-probing hardware camera...");
  try {
    const res = await fetch("/api/camera/reopen", { method: "POST" });
    const data = await res.json();
    if (data.camera_status && data.camera_status.is_real_camera) {
      if (window.showToast) window.showToast("Hardware webcam opened successfully!");
    } else {
      if (window.showToast) window.showToast("Camera probed — Ready");
    }
  } catch (e) {
    console.warn("Camera reload error:", e);
  }
  document.querySelectorAll(".camera-feed-img").forEach((img) => {
    img.src = "/video_feed?t=" + Date.now();
  });
};

// --- Frame and Tracking Handler ---

function handleFrameUpdate(data) {
  // 1. Telemetry HUD
  const fpsElements = document.querySelectorAll(".hud-fps");
  fpsElements.forEach((el) => (el.textContent = `${data.fps || 30} FPS`));
  const latencyElements = document.querySelectorAll(".hud-latency");
  latencyElements.forEach((el) => (el.textContent = `${data.latency_ms || 12} ms`));

  // 3. Gesture HUD
  const gesture = data.gesture || "neutral";
  const conf = data.gesture_confidence || 0;
  state.recognizedGesture = gesture;

  document.querySelectorAll(".hud-gesture-name").forEach((el) => {
    el.textContent = gesture.replace("_", " ");
  });
  document.querySelectorAll(".hud-gesture-conf").forEach((el) => {
    el.textContent = `${Math.round(conf * 100)}%`;
  });

  // 4. Instrument Handling & Audio Triggers
  if (isLivePianoActive() || isLiveThereminActive()) {
    if (isLivePianoActive() && data.instrument_mode === "piano") {
      handlePianoPreview(data.piano_hover_note, data.is_muted);
      handlePianoUpdate(data.active_note, data.is_muted);
    } else if (isLiveThereminActive() && data.instrument_mode === "theremin") {
      handlePianoPreview(null, true);
      handleThereminUpdate(data.theremin, data.is_muted);
    }
  }

  // 5. MotionScore Telemetry
  if (data.motionscore) {
    updateMotionScoreUI(data.motionscore);
  }
}

function handlePianoPreview(hoverMidi, isMuted) {
  const targetMidi = !isMuted && Number.isInteger(hoverMidi) ? hoverMidi : null;

  if (targetMidi === state.previewMidiNote) return;

  if (state.previewMidiNote !== null) {
    getLivePianoKeys(state.previewMidiNote).forEach((key) => key.classList.remove("preview"));
  }
  state.previewMidiNote = targetMidi;
  if (targetMidi !== null) {
    getLivePianoKeys(targetMidi).forEach((key) => key.classList.add("preview"));
  }
}

function getLivePianoKeys(midi = null) {
  const selector = midi === null ? ".piano-key" : `.piano-key[data-midi="${midi}"]`;
  return [...document.querySelectorAll(selector)].filter((key) => !key.classList.contains("ai-sample-display-key"));
}

// --- Air Piano Visual & Audio Sync ---

function handlePianoUpdate(activeNote, isMuted) {
  if (!isLivePianoActive()) return;
  const currentKeyElements = getLivePianoKeys();

  if (!activeNote || isMuted) {
    if (state.activeMidiNote !== null) {
      releaseLivePianoNote(state.activeMidiNote);
      state.activeMidiNote = null;
    }
    currentKeyElements.forEach((k) => k.classList.remove("active"));
    return;
  }

  const midi = activeNote.midi;
  if (midi !== state.activeMidiNote) {
    // Release previous note
    if (state.activeMidiNote !== null) {
      releaseLivePianoNote(state.activeMidiNote);
    }
    // Trigger new note
    triggerLivePianoNote(midi, 0.85);
    state.activeMidiNote = midi;

    // Highlight active key
    currentKeyElements.forEach((k) => {
      const kMidi = parseInt(k.getAttribute("data-midi"), 10);
      k.classList.toggle("active", kMidi === midi);
    });

    // Update note badge
    document.querySelectorAll(".hud-active-note").forEach((el) => {
      el.textContent = activeNote.name;
    });
    document.querySelectorAll(".hud-active-freq").forEach((el) => {
      el.textContent = `${activeNote.freq} Hz`;
    });
  }
}

// --- Continuous High-Performance Gesture Theremin Engine ---

let thereminPhase = 0;
let thereminTargetFreq = 440;
let thereminTargetAmp = 0;
let thereminCurrentFreq = 440;
let thereminCurrentAmp = 0;
let thereminReticleX = 0.5;
let thereminReticleY = 0.5;
let isHandTracked = false;
let isMouseDragging = false;

// Musical reference frequencies and note markers
const THEREMIN_GRID_FREQS = [
  { freq: 110, note: "A2" },
  { freq: 130.81, note: "C3" },
  { freq: 164.81, note: "E3" },
  { freq: 196.00, note: "G3" },
  { freq: 220, note: "A3" },
  { freq: 261.63, note: "C4" },
  { freq: 329.63, note: "E4" },
  { freq: 392.00, note: "G4" },
  { freq: 440, note: "A4 (440Hz)" },
  { freq: 523.25, note: "C5" },
  { freq: 659.25, note: "E5" },
  { freq: 783.99, note: "G5" },
  { freq: 880, note: "A5" },
  { freq: 1046.50, note: "C6" },
  { freq: 1318.51, note: "E6" },
  { freq: 1760, note: "A6" }
];

function freqToNormX(f) {
  // f = 110 * 2^(4 * x) => x = log2(f / 110) / 4
  return Math.max(0, Math.min(1, Math.log2(Math.max(110, f) / 110) / 4));
}

function normXToFreq(nx) {
  return 110.0 * Math.pow(2.0, nx * 4.0);
}

function initThereminVisualizer() {
  function renderLoop() {
    // Smooth lerp for visual fluidity
    thereminCurrentFreq += (thereminTargetFreq - thereminCurrentFreq) * 0.18;
    thereminCurrentAmp += (thereminTargetAmp - thereminCurrentAmp) * 0.2;
    thereminPhase += 0.04 + (thereminCurrentFreq / 1800) * 0.08;

    const canvases = document.querySelectorAll(".theremin-canvas");
    canvases.forEach((canvas) => {
      if (canvas.offsetParent !== null || canvas.clientWidth > 0) {
        renderThereminCanvas(canvas);
      }
    });

    requestAnimationFrame(renderLoop);
  }
  requestAnimationFrame(renderLoop);
}

function renderThereminCanvas(canvas) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return;

  const rect = canvas.getBoundingClientRect();
  const targetW = Math.max(300, Math.floor(rect.width || canvas.width));
  const targetH = Math.max(160, Math.floor(rect.height || canvas.height));

  if (canvas.width !== targetW || canvas.height !== targetH) {
    canvas.width = targetW;
    canvas.height = targetH;
  }

  const w = canvas.width;
  const h = canvas.height;

  // Background
  const bgGrad = ctx.createLinearGradient(0, 0, 0, h);
  bgGrad.addColorStop(0, "#101216");
  bgGrad.addColorStop(1, "#08090B");
  ctx.fillStyle = bgGrad;
  ctx.fillRect(0, 0, w, h);

  // Vertical Pitch Reference Lines
  THEREMIN_GRID_FREQS.forEach((item) => {
    const nx = freqToNormX(item.freq);
    const x = nx * w;
    const isMajor = item.note.startsWith("A") || item.note.startsWith("C");

    ctx.beginPath();
    ctx.strokeStyle = isMajor ? "rgba(183, 255, 90, 0.28)" : "rgba(164, 168, 175, 0.12)";
    ctx.lineWidth = isMajor ? 1.5 : 0.8;
    ctx.moveTo(x, 0);
    ctx.lineTo(x, h);
    ctx.stroke();

    // Pitch label at bottom
    if (isMajor && h > 130) {
      ctx.fillStyle = isMajor ? "#B7FF5A" : "rgba(183, 255, 90, 0.55)";
      ctx.font = "9px 'JetBrains Mono', monospace";
      ctx.fillText(item.note, x + 3, h - 6);
    }
  });

  // Horizontal Amplitude / dB Reference Lines
  [0.25, 0.5, 0.75, 1.0].forEach((ampLevel) => {
    const y = (1.0 - ampLevel) * h;
    ctx.beginPath();
    ctx.setLineDash([3, 5]);
    ctx.strokeStyle = "rgba(164, 168, 175, 0.12)";
    ctx.lineWidth = 1;
    ctx.moveTo(0, y);
    ctx.lineTo(w, y);
    ctx.stroke();
    ctx.setLineDash([]);

    if (w > 200) {
      ctx.fillStyle = "rgba(192, 216, 196, 0.4)";
      ctx.font = "9px monospace";
      ctx.fillText(`${Math.round(ampLevel * 100)}%`, 6, y - 3);
    }
  });

  const isActive = thereminCurrentAmp > 0.01;

  if (!isActive) {
    // Idle standby glowing beam
    const midY = h / 2;
    ctx.beginPath();
    ctx.strokeStyle = "rgba(183, 255, 90, 0.32)";
    ctx.lineWidth = 1.5;
    ctx.moveTo(0, midY);
    ctx.lineTo(w, midY);
    ctx.stroke();

    ctx.fillStyle = "rgba(183, 255, 90, 0.85)";
    ctx.font = "11px 'JetBrains Mono', monospace";
    ctx.textAlign = "center";
    ctx.fillText("CYBERNETIC THEREMIN ACTIVE — MOVE HAND OR CLICK & DRAG TO PLAY", w / 2, midY - 14);
    ctx.textAlign = "left";
    return;
  }

  // Active Multi-Harmonic Glowing Neon Oscilloscope Waveform
  const waveAmp = Math.min(h * 0.45, thereminCurrentAmp * h * 0.42);
  const midY = h * 0.5;
  const cycles = Math.max(1.5, (thereminCurrentFreq / 140));

  // Secondary Deep Teal harmonic wave
  ctx.beginPath();
  ctx.strokeStyle = "rgba(164, 168, 175, 0.42)";
  ctx.lineWidth = 2;
  for (let x = 0; x < w; x += 2) {
    const angle = (x / w) * cycles * 2 * Math.PI + thereminPhase;
    const y = midY + Math.sin(angle * 1.5) * (waveAmp * 0.65);
    if (x === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();

  // Primary Light Green Glowing Wave
  ctx.beginPath();
  ctx.strokeStyle = "#B7FF5A";
  ctx.shadowColor = "#B7FF5A";
  ctx.shadowBlur = 14;
  ctx.lineWidth = 3;
  for (let x = 0; x < w; x++) {
    const angle = (x / w) * cycles * 2 * Math.PI + thereminPhase;
    const y = midY + Math.sin(angle) * waveAmp;
    if (x === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.shadowBlur = 0;

  // Active Reticle & Crosshair Targeting Laser
  const rx = Math.max(0, Math.min(w, freqToNormX(thereminCurrentFreq) * w));
  const ry = Math.max(0, Math.min(h, (1.0 - Math.min(1.0, thereminCurrentAmp)) * h));

  // Vertical laser guide
  ctx.beginPath();
  ctx.strokeStyle = "rgba(183, 255, 90, 0.38)";
  ctx.lineWidth = 1;
  ctx.moveTo(rx, 0);
  ctx.lineTo(rx, h);
  ctx.stroke();

  // Horizontal laser guide
  ctx.beginPath();
  ctx.strokeStyle = "rgba(183, 255, 90, 0.38)";
  ctx.lineWidth = 1;
  ctx.moveTo(0, ry);
  ctx.lineTo(w, ry);
  ctx.stroke();

  // Glowing Reticle Target
  const pulse = Math.sin(Date.now() * 0.008) * 3;
  ctx.beginPath();
  ctx.arc(rx, ry, Math.max(6, 12 + pulse), 0, Math.PI * 2);
  ctx.strokeStyle = "#B7FF5A";
  ctx.lineWidth = 2;
  ctx.stroke();

  ctx.beginPath();
  ctx.arc(rx, ry, 3, 0, Math.PI * 2);
  ctx.fillStyle = "#fff";
  ctx.fill();

  // Digital Readout Tooltip
  const badgeText = `${Math.round(thereminCurrentFreq)} Hz | ${Math.round(thereminCurrentAmp * 100)}%`;
  ctx.font = "10px 'JetBrains Mono', monospace";
  const badgeWidth = ctx.measureText(badgeText).width + 12;
  const badgeX = Math.min(w - badgeWidth - 4, Math.max(4, rx - badgeWidth / 2));
  const badgeY = Math.max(20, ry - 18);

  ctx.fillStyle = "rgba(16, 18, 22, 0.94)";
  ctx.strokeStyle = "#30343B";
  ctx.lineWidth = 1;
  ctx.fillRect(badgeX, badgeY - 12, badgeWidth, 16);
  ctx.strokeRect(badgeX, badgeY - 12, badgeWidth, 16);

  ctx.fillStyle = "#B7FF5A";
  ctx.fillText(badgeText, badgeX + 6, badgeY);
}

// Interactive Ribbon Controller via Mouse & Touch
function setupThereminInteractions() {
  const canvases = document.querySelectorAll(".theremin-canvas");
  canvases.forEach((canvas) => {
    function processInput(clientX, clientY) {
      if (!isLiveThereminActive()) return;
      const rect = canvas.getBoundingClientRect();
      const nx = Math.max(0.0, Math.min(1.0, (clientX - rect.left) / rect.width));
      const ny = Math.max(0.0, Math.min(1.0, (clientY - rect.top) / rect.height));

      const freq = normXToFreq(nx);
      const amp = Math.max(0.02, Math.min(1.0, 1.0 - ny));

      isMouseDragging = true;
      thereminTargetFreq = freq;
      thereminTargetAmp = amp;
      state.activeThereminFreq = freq;
      state.activeThereminAmp = amp;

      if (window.audioEngine) {
        updateLiveTheremin(freq, amp, false);
      }

      document.querySelectorAll(".hud-theremin-freq").forEach((el) => {
        el.textContent = `${Math.round(freq)} Hz`;
      });
      document.querySelectorAll(".hud-theremin-amp").forEach((el) => {
        el.textContent = `${Math.round(amp * 100)}%`;
      });

      if (state.socket && state.socket.readyState === WebSocket.OPEN) {
        state.socket.send(JSON.stringify({
          action: "manual_theremin",
          freq: Math.round(freq * 10) / 10,
          amplitude: Math.round(amp * 100) / 100
        }));
      }
    }

    function stopInput() {
      if (!isLiveThereminActive()) return;
      if (isMouseDragging) {
        isMouseDragging = false;
        if (!isHandTracked) {
          thereminTargetAmp = 0.0;
          state.activeThereminAmp = 0.0;
          if (window.audioEngine) {
            window.audioEngine.updateTheremin(thereminCurrentFreq, 0.0, true);
          }
          document.querySelectorAll(".hud-theremin-amp").forEach((el) => {
            el.textContent = "0%";
          });
          if (state.socket && state.socket.readyState === WebSocket.OPEN) {
            state.socket.send(JSON.stringify({
              action: "manual_theremin",
              freq: Math.round(thereminCurrentFreq * 10) / 10,
              amplitude: 0.0,
              is_muted: true
            }));
          }
        }
      }
    }

    // Mouse handlers
    canvas.addEventListener("mousedown", (e) => {
      if (!isLiveThereminActive()) return;
      window.audioEngine.resumeContext();
      processInput(e.clientX, e.clientY);
    });
    canvas.addEventListener("mousemove", (e) => {
      if (isMouseDragging) processInput(e.clientX, e.clientY);
    });
    canvas.addEventListener("mouseup", stopInput);
    canvas.addEventListener("mouseleave", stopInput);

    // Touch handlers
    canvas.addEventListener("touchstart", (e) => {
      if (!isLiveThereminActive()) return;
      if (e.touches.length > 0) {
        e.preventDefault();
        window.audioEngine.resumeContext();
        processInput(e.touches[0].clientX, e.touches[0].clientY);
      }
    }, { passive: false });

    canvas.addEventListener("touchmove", (e) => {
      if (e.touches.length > 0) {
        e.preventDefault();
        processInput(e.touches[0].clientX, e.touches[0].clientY);
      }
    }, { passive: false });

    canvas.addEventListener("touchend", stopInput);
    canvas.addEventListener("touchcancel", stopInput);
  });
}

function handleThereminUpdate(thereminData, isMuted) {
  if (!isLiveThereminActive()) return;
  if (!thereminData || isMuted) {
    thereminTargetAmp = 0.0;
    isHandTracked = false;
    if (!isMouseDragging) {
      updateLiveTheremin(thereminCurrentFreq, 0, true);
      state.activeThereminAmp = 0;
      document.querySelectorAll(".hud-theremin-amp").forEach((el) => {
        el.textContent = "0%";
      });
    }
    return;
  }

  const { freq, amplitude, x, y } = thereminData;
  isHandTracked = true;
  thereminTargetFreq = freq;
  thereminTargetAmp = amplitude;
  thereminReticleX = x;
  thereminReticleY = y;
  state.activeThereminFreq = freq;
  state.activeThereminAmp = amplitude;

  if (!isMouseDragging) {
    updateLiveTheremin(freq, amplitude, false);
  }

  document.querySelectorAll(".hud-theremin-freq").forEach((el) => {
    el.textContent = `${Math.round(freq)} Hz`;
  });
  document.querySelectorAll(".hud-theremin-amp").forEach((el) => {
    el.textContent = `${Math.round(amplitude * 100)}%`;
  });
}

// --- MotionScore Presets Controller ---

const MOTIONSCORE_PRESETS = {
  ambient_flow: {
    id: "ambient_flow",
    name: "Ambient Flow",
    instrument_mode: "piano",
    waveform: "sine",
    filter_cutoff: 4500,
    root: "C",
    scale: "pentatonic",
    description: "Gentle movement extends reverb tails; finger spread opens filter sweeps."
  },
  classical_air_piano: {
    id: "classical_air_piano",
    name: "Classical Air Piano",
    instrument_mode: "piano",
    waveform: "triangle",
    filter_cutoff: 8000,
    root: "C",
    scale: "major",
    description: "Downward velocity drives dynamics; vertical position shifts octaves."
  },
  synthwave_motion: {
    id: "synthwave_motion",
    name: "Synthwave Motion",
    instrument_mode: "piano",
    waveform: "sawtooth",
    filter_cutoff: 9500,
    root: "A",
    scale: "minor",
    description: "Rapid motion triggers arpeggiator resonance sweeps and synthesizer bite."
  },
  meditation_theremin: {
    id: "meditation_theremin",
    name: "Meditation Theremin",
    instrument_mode: "theremin",
    waveform: "sine",
    filter_cutoff: 3500,
    root: "D",
    scale: "minor",
    description: "Pure sine wave portamento with soothing binaural beats."
  },
  experimental_sound_lab: {
    id: "experimental_sound_lab",
    name: "Experimental Sound Lab",
    instrument_mode: "theremin",
    waveform: "square",
    filter_cutoff: 12000,
    root: "F",
    scale: "chromatic",
    description: "High jerk motion triggers harmonic dissonance and ring modulation bursts."
  }
};

window.setMotionScorePreset = async function(presetId) {
  const preset = MOTIONSCORE_PRESETS[presetId];
  if (!preset) {
    console.warn("[MotionScore] Unknown preset:", presetId);
    return;
  }

  // 1. Notify backend over WebSocket
  if (state.socket && state.socket.readyState === WebSocket.OPEN) {
    state.socket.send(JSON.stringify({
      action: "set_motionscore_preset",
      preset_id: presetId
    }));
  }

  // 2. Configure audio synthesis engine
  if (window.audioEngine) {
    if (preset.instrument_mode === "piano") {
      window.audioEngine.setPianoWaveform(preset.waveform);
    } else {
      window.audioEngine.setThereminWaveform(preset.waveform);
    }
    window.audioEngine.setFilterCutoff(preset.filter_cutoff);
  }

  // 3. Switch instrument mode if needed
  if (preset.instrument_mode) {
    setInstrumentMode(preset.instrument_mode);
  }

  // 4. Update UI cards highlighting
  document.querySelectorAll("#view-motionscore .card").forEach((card) => {
    card.classList.remove("active-preset-card");
    const btn = card.querySelector("button");
    if (btn) {
      btn.textContent = "Select Preset";
      btn.classList.remove("btn-primary");
      btn.classList.add("btn-secondary");
    }
  });

  const selectedBtn = document.querySelector(`button[onclick*="'${presetId}'"]`);
  if (selectedBtn) {
    const parentCard = selectedBtn.closest(".card");
    if (parentCard) parentCard.classList.add("active-preset-card");
    selectedBtn.textContent = "✓ Active Preset";
    selectedBtn.classList.remove("btn-secondary");
    selectedBtn.classList.add("btn-primary");
  }

  // 5. Toast Notification
  showToast(`MotionScore Preset Active: ${preset.name}`);
};

window.setThereminWaveform = function(waveform, btn) {
  if (window.audioEngine) {
    window.audioEngine.setThereminWaveform(waveform);
  }
  if (btn && btn.parentElement) {
    btn.parentElement.querySelectorAll("button").forEach((b) => b.classList.remove("active-waveform"));
    btn.classList.add("active-waveform");
  }
  showToast(`Theremin Waveform: ${waveform.toUpperCase()}`);
};

window.showToast = function(msg) {
  const toast = document.getElementById("studio-toast");
  if (!toast) return;
  toast.innerHTML = `<span style="color: var(--accent-cyan); font-size: 16px;">✦</span> ${msg}`;
  toast.classList.add("show");
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => {
    toast.classList.remove("show");
  }, 2800);
};

// --- MotionScore Dashboard ---

function updateMotionScoreUI(motion) {
  const speedFill = document.getElementById("bar-motion-speed");
  if (speedFill) speedFill.style.width = `${Math.min(100, (motion.normalized_speed || 0) * 100)}%`;
  const speedText = document.getElementById("text-motion-speed");
  if (speedText) speedText.textContent = `${motion.speed || 0}`;

  const smoothFill = document.getElementById("bar-motion-smoothness");
  if (smoothFill) smoothFill.style.width = `${Math.min(100, (motion.smoothness || 1) * 100)}%`;
  const smoothText = document.getElementById("text-motion-smoothness");
  if (smoothText) smoothText.textContent = `${Math.round((motion.smoothness || 1) * 100)}%`;

  const accelText = document.getElementById("text-motion-accel");
  if (accelText) accelText.textContent = `${motion.acceleration || 0}`;

  const jerkText = document.getElementById("text-motion-jerk");
  if (jerkText) jerkText.textContent = `${motion.jerk || 0}`;

  if (motion.expressive_controls) {
    const cutoffText = document.getElementById("text-motion-cutoff");
    if (cutoffText) cutoffText.textContent = `${motion.expressive_controls.filter_cutoff_hz} Hz`;
    const reverbText = document.getElementById("text-motion-reverb");
    if (reverbText) reverbText.textContent = `${Math.round(motion.expressive_controls.reverb_depth * 100)}%`;
  }
}

// --- Keyboard Fallback Accessibility ---

function setupKeyboardFallback() {
  window.addEventListener("keydown", (e) => {
    const key = e.key.toLowerCase();
    if (isLivePianoActive() && KEYBOARD_MAP[key] && !activeKeysPressed.has(key)) {
      activeKeysPressed.add(key);
      const midi = KEYBOARD_MAP[key];
      triggerLivePianoNote(midi, 0.8);
      highlightKeyByMidi(midi, true);
    }
  });

  window.addEventListener("keyup", (e) => {
    const key = e.key.toLowerCase();
    if (KEYBOARD_MAP[key] && activeKeysPressed.has(key)) {
      activeKeysPressed.delete(key);
      const midi = KEYBOARD_MAP[key];
            releaseLivePianoNote(midi);
      highlightKeyByMidi(midi, false);
    }
  });
}

function highlightKeyByMidi(midi, isActive) {
  getLivePianoKeys(midi).forEach((k) => {
    k.classList.toggle("active", isActive);
  });
}

// --- Load Keyboard Layout ---

async function loadKeyboardLayout() {
  try {
    const res = await fetch("/api/scales?root=C&scale_type=major");
    const data = await res.json();
    state.keyboardLayout = data.keyboard_layout;
    renderKeyboardKeys(data.keyboard_layout);
  } catch (e) {
    console.error("Failed to load keyboard layout:", e);
  }
}

function renderKeyboardKeys(keys) {
  const containers = document.querySelectorAll(".piano-keys");
  containers.forEach((container) => {
    container.innerHTML = "";
    keys.forEach((k) => {
      const keyEl = document.createElement("div");
      keyEl.className = `piano-key ${k.key_type === "white" ? "key-white" : "key-black"}`;
      if (container.classList.contains("ai-sample-keyboard")) keyEl.classList.add("ai-sample-display-key");
      keyEl.setAttribute("data-midi", k.midi);
      if (k.key_type === "black") {
        keyEl.style.left = `${k.x_start * 100}%`;
        keyEl.style.width = `${k.width * 100}%`;
      }

      const label = document.createElement("span");
      label.className = "key-label";
      label.textContent = k.name;
      keyEl.appendChild(label);

      // The AI Samples keyboard is a playback display, not a second instrument input.
      if (!container.classList.contains("ai-sample-keyboard")) {
        keyEl.addEventListener("mousedown", () => {
          triggerLivePianoNote(k.midi, 0.8);
        });
        keyEl.addEventListener("mouseup", () => releaseLivePianoNote(k.midi));
        keyEl.addEventListener("mouseleave", () => releaseLivePianoNote(k.midi));
      }

      container.appendChild(keyEl);
    });
  });
}

// --- Recording & Piano Roll ---

function setupRecordingControls() {
  const recBtn = document.getElementById("btn-toggle-rec");
  if (recBtn) {
    recBtn.addEventListener("click", () => {
      if (!state.isRecording) {
        state.isRecording = true;
        recBtn.classList.add("btn-danger");
        recBtn.textContent = "STOP RECORDING";
        if (state.socket) state.socket.send(JSON.stringify({ action: "start_recording", name: `Session ${new Date().toLocaleTimeString()}` }));
      } else {
        state.isRecording = false;
        recBtn.classList.remove("btn-danger");
        recBtn.textContent = "START RECORDING";
        if (state.socket) state.socket.send(JSON.stringify({ action: "stop_recording" }));
      }
    });
  }
}

async function loadRecordingsList() {
  try {
    const res = await fetch("/api/recordings");
    const data = await res.json();
    const listEl = document.getElementById("recordings-list");
    if (!listEl) return;
    listEl.innerHTML = "";

    if (data.recordings.length === 0) {
      listEl.innerHTML = `<div style="color: var(--text-muted); font-size: 13px;">No recorded sessions yet. Click 'Start Recording' to capture a performance.</div>`;
      return;
    }

    data.recordings.forEach((rec) => {
      const item = document.createElement("div");
      item.className = "card";
      item.style.marginBottom = "10px";
      item.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <div>
            <div style="font-weight: 700;">${rec.name}</div>
            <div style="font-size: 12px; color: var(--text-secondary);">${rec.instrument.toUpperCase()} | ${rec.duration}s | ${rec.event_count} events | ${rec.created_at}</div>
          </div>
          <div style="display: flex; gap: 8px;">
            <a href="/api/recordings/${rec.id}/export/wav" class="btn btn-secondary btn-sm" download>WAV</a>
            <a href="/api/recordings/${rec.id}/export/midi" class="btn btn-secondary btn-sm" download>MIDI</a>
            <button class="btn btn-danger btn-sm" onclick="deleteRecording('${rec.id}')">Delete</button>
          </div>
        </div>
      `;
      listEl.appendChild(item);
    });
  } catch (e) {
    console.error("Failed to load recordings:", e);
  }
}

window.deleteRecording = async function(id) {
  if (confirm("Delete recording?")) {
    await fetch(`/api/recordings/${id}`, { method: "DELETE" });
    loadRecordingsList();
  }
};

// --- Calibration Setup ---

function setupCalibrationControls() {
  const saveBtn = document.getElementById("btn-save-calib");
  if (saveBtn) {
    saveBtn.addEventListener("click", async () => {
      const x_min = parseFloat(document.getElementById("slider-calib-xmin").value);
      const x_max = parseFloat(document.getElementById("slider-calib-xmax").value);
      const y_min = parseFloat(document.getElementById("slider-calib-ymin").value);
      const y_max = parseFloat(document.getElementById("slider-calib-ymax").value);
      const sens = parseFloat(document.getElementById("slider-calib-sens").value);

      await fetch("/api/calibration", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          x_min, x_max, y_min, y_max,
          deadzone_bottom: 0.88,
          sensitivity: sens,
          mirrored: true,
        }),
      });
      state.calibration = {
        ...state.calibration,
        x_min, x_max, y_min, y_max,
        sensitivity: sens,
      };
      alert("Calibration saved successfully!");
    });
  }
}

async function loadCalibrationData() {
  try {
    const res = await fetch("/api/calibration");
    const data = await res.json();
    state.calibration = { ...state.calibration, ...data };
    if (document.getElementById("slider-calib-xmin")) {
      document.getElementById("slider-calib-xmin").value = data.x_min;
      document.getElementById("slider-calib-xmax").value = data.x_max;
      document.getElementById("slider-calib-ymin").value = data.y_min;
      document.getElementById("slider-calib-ymax").value = data.y_max;
      document.getElementById("slider-calib-sens").value = data.sensitivity;
    }
  } catch (e) {}
}

// --- VisionLab Evaluator ---

window.runVisionLabEvaluation = async function() {
  const btn = document.getElementById("btn-run-eval");
  if (btn) btn.textContent = "Benchmarking...";
  try {
    const res = await fetch("/api/visionlab/evaluate", { method: "POST" });
    const report = await res.json();
    renderVisionLabReport(report);
  } catch (e) {
    alert("Evaluation failed: " + e.message);
  } finally {
    if (btn) btn.textContent = "Run Quantitative Evaluation";
  }
};

function renderVisionLabReport(report) {
  document.getElementById("eval-accuracy").textContent = `${report.overall_accuracy_percent}%`;
  document.getElementById("eval-samples").textContent = `${report.total_benchmark_samples}`;
  document.getElementById("eval-time").textContent = `${report.evaluation_time_ms} ms`;
  document.getElementById("eval-sample-sources").innerHTML =
    `Generated prototypes: ${report.generated_prototype_samples}<br>Saved gestures: ${report.saved_gesture_samples}`;

  // Render Confusion Matrix
  const table = document.getElementById("confusion-matrix-table");
  if (!table) return;

  const classes = Object.keys(report.confusion_matrix);
  let html = "<thead><tr><th>True \\ Pred</th>";
  classes.forEach((c) => (html += `<th>${c.replace("_", " ")}</th>`));
  html += "</tr></thead><tbody>";

  classes.forEach((trueClass) => {
    html += `<tr><td><strong>${trueClass.replace("_", " ")}</strong></td>`;
    classes.forEach((predClass) => {
      const val = report.confusion_matrix[trueClass][predClass] || 0;
      const cellClass = val > 0 && trueClass === predClass ? "cell-high" : val === 0 ? "cell-zero" : "";
      html += `<td class="${cellClass}">${val}</td>`;
    });
    html += "</tr>";
  });
  html += "</tbody>";
  table.innerHTML = html;
}

async function loadSettingsCameraStatus() {
  const statusEl = document.getElementById("settings-camera-status");
  if (!statusEl) return;
  statusEl.textContent = "Checking…";
  try {
    const response = await fetch("/api/status");
    if (!response.ok) throw new Error("Status request failed");
    const { camera } = await response.json();
    if (!camera || !camera.is_running) {
      statusEl.textContent = "Camera is not running.";
    } else if (camera.is_real_camera) {
      statusEl.textContent = `Physical camera active${camera.fps ? ` (${camera.fps} FPS)` : ""}.`;
    } else {
      statusEl.textContent = "Synthetic fallback feed active; physical camera unavailable.";
    }
  } catch (_) {
    statusEl.textContent = "Camera status unavailable.";
  }
}

// Audio controls setup
function setupAudioControls() {
  const volSlider = document.getElementById("slider-master-volume");
  if (volSlider) {
    volSlider.addEventListener("input", (e) => {
      window.audioEngine.setMasterVolume(parseFloat(e.target.value));
    });
  }
  const cutoffSlider = document.getElementById("slider-filter-cutoff");
  if (cutoffSlider) {
    cutoffSlider.addEventListener("input", (e) => {
      window.audioEngine.setFilterCutoff(parseFloat(e.target.value));
    });
  }
}
