"""AIRWAVE AI - Main Application Server & Orchestrator

Entry point for AIRWAVE AI Studio.
Combines FastAPI REST APIs, WebSocket streaming, computer vision worker thread,
audio synthesis, database persistence, and static UI delivery.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
import asyncio
import json
import cv2
import numpy as np
import time
import threading
from pathlib import Path

from app.config import settings, FRONTEND_DIR, MODELS_DIR
from app.vision.camera import CameraManager
from app.vision.hand_tracker import HandTracker
from app.vision.calibration import CalibrationManager
from app.gestures.recognizer import GestureRecognizer, resolve_piano_gesture
from app.gestures.classifier import GestureMLClassifier
from app.gestures.mappings import GestureMappingEngine
from app.audio.synthesizer import AudioSynthesizer
from app.music.scales import (
    get_keyboard_layout,
    get_piano_hover_and_target,
    quantize_to_scale,
    midi_to_freq,
    midi_to_note_info,
)
from app.music.motion_score import MotionScoreTracker
from app.recording.recorder import SessionRecorder
from app.ai.music_copilot import MusicCopilot
from app.storage.database import init_database
from app.storage.repositories import CalibrationRepository
from app.diagnostics.metrics import SystemMetricsCollector
from app.diagnostics.evaluation import VisionLabEvaluator
from app.api.routes import router as api_router
from app.api.websocket import manager as ws_manager

# --- Global Engine Singletons ---
camera_manager: CameraManager = None
hand_tracker: HandTracker = None
calibration_mgr: CalibrationManager = None
gesture_recognizer: GestureRecognizer = None
gesture_classifier: GestureMLClassifier = None
mapping_engine: GestureMappingEngine = None
audio_synthesizer: AudioSynthesizer = None
motionscore_tracker: MotionScoreTracker = None
session_recorder: SessionRecorder = None
copilot: MusicCopilot = None
metrics_collector: SystemMetricsCollector = None
visionlab_evaluator: VisionLabEvaluator = None

# Global instrument state
instrument_state = {
    "mode": "piano",  # 'piano' or 'theremin'
    "root": "C",
    "scale": "major",
    "active_midi_note": None,
    "active_theremin_freq": 440.0,
    "active_theremin_amp": 0.0,
    "current_gesture": "neutral",
    "is_muted": False,
    "octave_shift": 0,
}

# Worker thread flag and locks
is_pipeline_running = False
pipeline_thread = None
main_event_loop = None
latest_annotated_frame = None
frame_lock = threading.Lock()


def vision_processing_loop():
    """
    Core high-performance background thread:
    Captures frame -> MediaPipe inference -> smooths -> recognizes gestures ->
    evaluates MotionScore -> triggers notes/theremin audio -> schedules WS broadcast.
    """
    global is_pipeline_running, instrument_state

    # 25-key keyboard layout (MIDI 48 to 72)
    keys_layout = get_keyboard_layout(start_midi=48, num_keys=25)

    last_triggered_note = None

    while is_pipeline_running:
        loop_start = time.time()
        ret, frame = camera_manager.read()
        if not ret or frame is None:
            time.sleep(0.01)
            continue

        # 1. MediaPipe Hand Landmark Inference
        tracking_result = hand_tracker.process_frame(frame)
        hands = tracking_result.get("hands", [])
        latency_ms = tracking_result.get("latency_ms", 0.0)

        # Record telemetry
        metrics_collector.record_frame(detected=len(hands) > 0, latency_ms=latency_ms)

        current_note_info = None
        theremin_data = None
        recognized_gesture = "neutral"
        gesture_conf = 0.0
        motion_data = {}
        piano_hover_note = None

        if hands:
            primary_hand = hands[0]
            secondary_hand = hands[1] if len(hands) > 1 else None

            # 2. Gesture Recognition
            g_res = gesture_recognizer.recognize(primary_hand["landmarks"], primary_hand["label"])
            recognized_gesture = g_res["gesture"]
            gesture_conf = g_res["confidence"]

            # 3. MotionScore AI Calculation
            motion_data = motionscore_tracker.update(primary_hand["primary_tip"], secondary_hand)

            # 4. Calibration & Spatial Normalization
            raw_tip = primary_hand["primary_tip"]
            calibration_x = (
                1.0 - raw_tip["x"] if calibration_mgr.mirrored else raw_tip["x"]
            )
            norm_x, norm_y, is_muted = calibration_mgr.normalize_coordinate(
                calibration_x, raw_tip["y"]
            )
            is_in_playing_area = calibration_mgr.is_within_bounds(
                calibration_x, raw_tip["y"]
            )

            piano_pinch_active = (
                instrument_state["mode"] == "piano"
                and g_res.get("features", {}).get("pinch_active", False)
            )
            if piano_pinch_active:
                # Give a valid piano pinch priority over a simultaneous fist label.
                recognized_gesture = resolve_piano_gesture(
                    recognized_gesture, g_res.get("features", {})
                )
            instrument_state["current_gesture"] = recognized_gesture

            piano_hover_key, piano_target_key = (None, None)
            if instrument_state["mode"] == "piano":
                piano_hover_key, piano_target_key = get_piano_hover_and_target(
                    keys_layout,
                    norm_x,
                    is_in_playing_area,
                    is_muted,
                    piano_pinch_active,
                )
                if piano_hover_key is not None:
                    piano_hover_note = piano_hover_key["midi"]

            # Check mute gestures
            if (recognized_gesture == "closed_fist" and not piano_pinch_active) or is_muted:
                instrument_state["is_muted"] = True
                if last_triggered_note is not None:
                    audio_synthesizer.note_off(last_triggered_note)
                    session_recorder.record_event("note_off", {"note": last_triggered_note})
                    last_triggered_note = None
                    instrument_state["active_midi_note"] = None
                audio_synthesizer.update_theremin(440.0, 0.0, is_muted=True)
            else:
                instrument_state["is_muted"] = False

                # Handle gesture actions
                if g_res.get("is_trigger"):
                    action = mapping_engine.get_action(recognized_gesture, instrument_state["mode"])
                    if action == "octave_up":
                        instrument_state["octave_shift"] = (instrument_state["octave_shift"] + 1) % 3
                    elif action == "cycle_waveform":
                        waves = ["sine", "triangle", "sawtooth", "square"]
                        curr_wave = audio_synthesizer.theremin.waveform
                        nxt_wave = waves[(waves.index(curr_wave) + 1) % len(waves)]
                        audio_synthesizer.set_theremin_waveform(nxt_wave)
                    elif action == "mute_all":
                        audio_synthesizer.all_notes_off()
                        last_triggered_note = None

                # 5. Instrument Interaction
                if instrument_state["mode"] == "piano":
                    target_key = piano_target_key

                    if target_key:
                        target_midi = target_key["midi"]
                        if target_midi != last_triggered_note:
                            if last_triggered_note is not None:
                                audio_synthesizer.note_off(last_triggered_note)
                                session_recorder.record_event(
                                    "note_off", {"note": last_triggered_note}
                                )

                            velocity = 0.5 + (1.0 - norm_y) * 0.5
                            audio_synthesizer.note_on(target_midi, velocity=velocity)
                            session_recorder.record_event(
                                "note_on",
                                {"note": target_midi, "velocity": round(velocity, 2)},
                            )
                            last_triggered_note = target_midi
                            instrument_state["active_midi_note"] = target_midi
                    else:
                        if last_triggered_note is not None:
                            audio_synthesizer.note_off(last_triggered_note)
                            session_recorder.record_event(
                                "note_off", {"note": last_triggered_note}
                            )
                            last_triggered_note = None
                            instrument_state["active_midi_note"] = None

                    if last_triggered_note is not None:
                        current_note_info = midi_to_note_info(last_triggered_note)

                elif instrument_state["mode"] == "theremin":
                    # Continuous Theremin
                    # Horizontal position -> Pitch (e.g. 100 Hz to 1800 Hz)
                    base_freq = 110.0 * (2.0 ** (norm_x * 4.0))  # 4-octave sweep
                    # Vertical position -> Volume (higher hand = louder)
                    amplitude = max(0.0, min(1.0, 1.0 - norm_y))
                    vibrato_depth = max(0.0, primary_hand.get("spread", 0.0) * 0.04)

                    audio_synthesizer.update_theremin(
                        freq=base_freq,
                        amplitude=amplitude,
                        is_muted=False,
                        vibrato_depth=vibrato_depth,
                    )
                    session_recorder.record_event("theremin_update", {
                        "freq": round(base_freq, 1),
                        "amplitude": round(amplitude, 2),
                    })

                    theremin_data = {
                        "freq": round(base_freq, 1),
                        "amplitude": round(amplitude, 2),
                        "x": norm_x,
                        "y": norm_y,
                    }
                    instrument_state["active_theremin_freq"] = round(base_freq, 1)
                    instrument_state["active_theremin_amp"] = round(amplitude, 2)
        else:
            # No hands in frame: silence active notes
            if last_triggered_note is not None:
                audio_synthesizer.note_off(last_triggered_note)
                session_recorder.record_event("note_off", {"note": last_triggered_note})
                last_triggered_note = None
            audio_synthesizer.update_theremin(440.0, 0.0, is_muted=True)
            instrument_state["active_midi_note"] = None
            instrument_state["current_gesture"] = "neutral"

        # 6. Render overlay frame
        annotated_frame = hand_tracker.render_overlay(frame, tracking_result)
        with frame_lock:
            latest_annotated_frame = annotated_frame.copy()

        # 7. Broadcast state via WebSocket
        if ws_manager.active_connections and main_event_loop and main_event_loop.is_running():
            state_msg = {
                "type": "frame_update",
                "hands_count": len(hands),
                "hands": hands,
                "gesture": recognized_gesture,
                "gesture_confidence": gesture_conf,
                "active_note": current_note_info,
                "theremin": theremin_data,
                "motionscore": motion_data,
                "fps": camera_manager.current_fps,
                "latency_ms": latency_ms,
                "instrument_mode": instrument_state["mode"],
                "is_muted": instrument_state["is_muted"],
                "piano_hover_note": piano_hover_note,
            }
            # Schedule async broadcast in the running server event loop
            try:
                asyncio.run_coroutine_threadsafe(ws_manager.broadcast(state_msg), main_event_loop)
            except Exception:
                pass

        # Target ~30 FPS loop
        time_to_sleep = (1.0 / 30.0) - (time.time() - loop_start)
        if time_to_sleep > 0:
            time.sleep(time_to_sleep)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and graceful shutdown handler."""
    global camera_manager, hand_tracker, calibration_mgr, gesture_recognizer, gesture_classifier
    global mapping_engine, audio_synthesizer, motionscore_tracker, session_recorder, copilot
    global metrics_collector, visionlab_evaluator, is_pipeline_running, pipeline_thread
    global main_event_loop

    main_event_loop = asyncio.get_running_loop()

    print("[AIRWAVE AI] Initializing studio core engines...")
    init_database()

    # Subsystems
    camera_manager = CameraManager(camera_index=settings.CAMERA_INDEX, mirrored=settings.MIRROR_CAMERA)
    camera_manager.start()

    hand_tracker = HandTracker(
        model_path=settings.MODEL_PATH,
        num_hands=settings.NUM_HANDS,
        min_detection_confidence=settings.MIN_DETECTION_CONFIDENCE,
        min_tracking_confidence=settings.MIN_TRACKING_CONFIDENCE,
    )
    calibration_mgr = CalibrationManager(mirrored=settings.MIRROR_CAMERA)
    # Load saved calibration if present
    saved_calib = CalibrationRepository.get()
    if saved_calib:
        calibration_mgr.load_dict(saved_calib)

    gesture_recognizer = GestureRecognizer()
    gesture_classifier = GestureMLClassifier()
    mapping_engine = GestureMappingEngine()
    audio_synthesizer = AudioSynthesizer(sample_rate=settings.AUDIO_SAMPLE_RATE, master_volume=settings.MASTER_VOLUME)
    audio_synthesizer.start_realtime_audio()

    motionscore_tracker = MotionScoreTracker()
    session_recorder = SessionRecorder()
    copilot = MusicCopilot(api_key=settings.ANTHROPIC_API_KEY)
    metrics_collector = SystemMetricsCollector()
    visionlab_evaluator = VisionLabEvaluator(classifier=gesture_classifier)

    # Start computer vision processing thread
    is_pipeline_running = True
    pipeline_thread = threading.Thread(target=vision_processing_loop, daemon=True)
    pipeline_thread.start()
    print("[AIRWAVE AI] Studio launched successfully. Ready for touchless musical creation!")

    yield

    # Graceful Shutdown
    print("[AIRWAVE AI] Shutting down studio engines...")
    is_pipeline_running = False
    if pipeline_thread and pipeline_thread.is_alive():
        pipeline_thread.join(timeout=1.5)
    if camera_manager:
        camera_manager.stop()
    if audio_synthesizer:
        audio_synthesizer.stop()
    print("[AIRWAVE AI] All resources cleaned up successfully.")


app = FastAPI(
    title="AIRWAVE AI Studio",
    description="The Future of Touchless Music Creation - Virtual Air Piano & Gesture Theremin",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# REST routes
app.include_router(api_router)


# WebSocket endpoint
@app.websocket("/ws/stream")
async def websocket_stream_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                action = msg.get("action")
                if action == "set_instrument_mode":
                    mode = msg.get("mode", "piano")
                    instrument_state["mode"] = mode
                elif action == "set_scale":
                    instrument_state["root"] = msg.get("root", "C")
                    instrument_state["scale"] = msg.get("scale", "major")
                elif action == "set_motionscore_preset":
                    preset_id = msg.get("preset_id")
                    motionscore_tracker.set_preset(preset_id)
                elif action == "start_recording":
                    name = msg.get("name", "New Performance")
                    session_recorder.start_recording(session_name=name, mode=instrument_state["mode"])
                elif action == "stop_recording":
                    summary = session_recorder.stop_recording()
                    if summary:
                        from app.storage.repositories import RecordingRepository
                        RecordingRepository.save(summary)
                        await websocket.send_json({"type": "recording_stopped", "session": summary})
                elif action == "manual_note_on":
                    note = int(msg.get("note", 60))
                    vel = float(msg.get("velocity", 0.8))
                    audio_synthesizer.note_on(note, vel)
                    session_recorder.record_event("note_on", {"note": note, "velocity": vel})
                elif action == "manual_note_off":
                    note = int(msg.get("note", 60))
                    audio_synthesizer.note_off(note)
                    session_recorder.record_event("note_off", {"note": note})
                elif action == "manual_theremin":
                    freq = float(msg.get("freq", 440.0))
                    amp = float(msg.get("amplitude", 0.0))
                    is_muted = bool(msg.get("is_muted", amp <= 0.001))
                    audio_synthesizer.update_theremin(freq, amp, is_muted=is_muted)
                    if not is_muted:
                        session_recorder.record_event("theremin_update", {"freq": round(freq, 1), "amplitude": round(amp, 2)})
            except Exception as e:
                print(f"[WS] Error processing client message: {e}")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)


# Video Stream MJPEG route
@app.get("/video_feed")
async def video_feed():
    async def frame_generator():
        while True:
            frame_to_send = None
            with frame_lock:
                if latest_annotated_frame is not None:
                    frame_to_send = latest_annotated_frame.copy()
            if frame_to_send is None and camera_manager:
                ret, raw = camera_manager.read()
                if ret and raw is not None:
                    frame_to_send = raw

            if frame_to_send is not None:
                _, jpeg = cv2.imencode(".jpg", frame_to_send, [cv2.IMWRITE_JPEG_QUALITY, 65])
                try:
                    yield (b"--frame\r\n"
                           b"Content-Type: image/jpeg\r\n\r\n" + jpeg.tobytes() + b"\r\n")
                except (GeneratorExit, asyncio.CancelledError):
                    break
            await asyncio.sleep(0.033)
    return StreamingResponse(frame_generator(), media_type="multipart/x-mixed-replace; boundary=frame")


# Mount static models and frontend
if MODELS_DIR.exists():
    app.mount("/models", StaticFiles(directory=str(MODELS_DIR)), name="models")

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def serve_index():
        index_file = FRONTEND_DIR / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return {"message": "AIRWAVE AI Studio Backend Running"}
