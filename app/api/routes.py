"""AIRWAVE AI - API: REST Endpoints & Service Controllers

Exposes APIs for instruments, scales, chords, AI Copilot, recordings,
audio file exports (WAV/MIDI), calibration, and VisionLab diagnostics.
"""

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import os
import cv2
import json
import time
from pathlib import Path

from app.config import settings, RECORDINGS_DIR
from app.music.scales import NOTE_NAMES, SCALE_INTERVALS, get_scale_notes, get_keyboard_layout
from app.music.chords import PROGRESSION_PRESETS, get_diatonic_chords, generate_progression
from app.music.melody import PRACTICE_EXERCISES, generate_melody_motif, score_practice_attempt
from app.music.motion_score import MOTIONSCORE_PRESETS
from app.storage.repositories import RecordingRepository, CalibrationRepository, GestureSampleRepository
from app.recording.export import export_session_to_wav, export_session_to_midi_file

router = APIRouter(prefix="/api")


# --- Request Bodies ---
class CopilotQueryRequest(BaseModel):
    prompt: str
    current_context: Optional[Dict[str, Any]] = None


class PracticeScoreRequest(BaseModel):
    expected_midis: List[int]
    played_midis: List[int]


class SaveRecordingRequest(BaseModel):
    name: str
    instrument: str
    duration: float
    events: List[Dict[str, Any]]


class CalibrationUpdateRequest(BaseModel):
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    deadzone_bottom: float
    sensitivity: float
    mirrored: bool


class GestureSampleRequest(BaseModel):
    label: str
    landmarks: List[Dict[str, float]]


# --- Routes ---

@router.get("/status")
def get_system_status():
    """System health and subsystem initialization states."""
    from app.main import camera_manager, hand_tracker, audio_synthesizer, metrics_collector, copilot
    return {
        "status": "online",
        "camera": camera_manager.get_status() if camera_manager else {},
        "tracker_initialized": hand_tracker.is_initialized if hand_tracker else False,
        "audio_mixer_active": audio_synthesizer.is_mixer_initialized if audio_synthesizer else False,
        "claude_available": copilot.claude_client.is_available() if copilot else False,
        "telemetry": metrics_collector.get_telemetry() if metrics_collector else {},
    }


@router.get("/scales")
def list_scales(root: str = "C", scale_type: str = "major", start_octave: int = 3, num_octaves: int = 2):
    """Retrieve scale definitions, note sequences, and full keyboard layouts."""
    notes = get_scale_notes(root=root, scale_type=scale_type, start_octave=start_octave, num_octaves=num_octaves)
    layout = get_keyboard_layout(start_midi=48, num_keys=25)
    return {
        "available_scales": list(SCALE_INTERVALS.keys()),
        "root_notes": NOTE_NAMES,
        "selected_scale": {
            "root": root,
            "scale_type": scale_type,
            "notes": notes,
        },
        "keyboard_layout": layout,
    }


@router.get("/progressions")
def get_progressions(root: str = "C", scale_type: str = "major"):
    """Get diatonic chords and harmonic progression presets."""
    diatonic = get_diatonic_chords(root=root, scale_type=scale_type)
    presets = []
    for key in PROGRESSION_PRESETS.keys():
        presets.append(generate_progression(key, root=root, scale_type=scale_type))
    return {
        "root": root,
        "scale": scale_type,
        "diatonic_chords": diatonic,
        "progression_presets": presets,
    }


@router.post("/copilot")
def query_copilot(req: CopilotQueryRequest):
    """Query AI Music Copilot (Claude API or offline music engine)."""
    from app.main import copilot
    if not copilot:
        raise HTTPException(status_code=500, detail="Copilot engine not initialized")
    result = copilot.process_query(req.prompt, req.current_context)
    return result


@router.get("/exercises")
def list_exercises():
    """List beginner practice mode exercises."""
    return {"exercises": PRACTICE_EXERCISES}


@router.post("/exercises/score")
def score_exercise(req: PracticeScoreRequest):
    """Score a user's practice performance attempt."""
    score = score_practice_attempt(req.expected_midis, req.played_midis)
    return score


@router.get("/recordings")
def get_recordings():
    """List all saved performance sessions."""
    return {"recordings": RecordingRepository.get_all()}


@router.get("/recordings/{rec_id}")
def get_recording(rec_id: str):
    """Get full session data with event list for piano roll playback."""
    rec = RecordingRepository.get_by_id(rec_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Recording not found")
    return rec


@router.post("/recordings/save")
def save_recording(req: SaveRecordingRequest):
    """Save performance session and automatically render WAV and MIDI files."""
    rec_id = f"rec_{int(time.time())}"
    wav_path = str(RECORDINGS_DIR / f"{rec_id}.wav")
    midi_path = str(RECORDINGS_DIR / f"{rec_id}.mid")

    # Generate files
    export_session_to_wav(req.events, wav_path)
    export_session_to_midi_file(req.events, midi_path)

    record_data = {
        "id": rec_id,
        "name": req.name,
        "instrument": req.instrument,
        "duration": req.duration,
        "event_count": len(req.events),
        "events": req.events,
        "wav_path": wav_path,
        "midi_path": midi_path,
    }
    saved_id = RecordingRepository.save(record_data)
    return {"success": True, "id": saved_id, "wav_path": wav_path, "midi_path": midi_path}


@router.delete("/recordings/{rec_id}")
def delete_recording(rec_id: str):
    """Delete a recording and associated audio files."""
    rec = RecordingRepository.get_by_id(rec_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Recording not found")

    for path_key in ["wav_path", "midi_path"]:
        if rec.get(path_key) and os.path.exists(rec[path_key]):
            try:
                os.remove(rec[path_key])
            except Exception:
                pass

    success = RecordingRepository.delete(rec_id)
    return {"success": success}


@router.get("/recordings/{rec_id}/export/wav")
def download_wav(rec_id: str):
    """Download performance as a WAV audio file."""
    rec = RecordingRepository.get_by_id(rec_id)
    if not rec or not rec.get("wav_path") or not os.path.exists(rec["wav_path"]):
        raise HTTPException(status_code=404, detail="WAV file not found")
    return FileResponse(rec["wav_path"], media_type="audio/wav", filename=f"{rec['name']}.wav")


@router.get("/recordings/{rec_id}/export/midi")
def download_midi(rec_id: str):
    """Download performance as a Standard MIDI file."""
    rec = RecordingRepository.get_by_id(rec_id)
    if not rec or not rec.get("midi_path") or not os.path.exists(rec["midi_path"]):
        raise HTTPException(status_code=404, detail="MIDI file not found")
    return FileResponse(rec["midi_path"], media_type="audio/midi", filename=f"{rec['name']}.mid")


@router.get("/calibration")
def get_calibration():
    """Get active spatial calibration boundaries."""
    from app.main import calibration_mgr
    return calibration_mgr.to_dict()


@router.post("/calibration")
def update_calibration(req: CalibrationUpdateRequest):
    """Update active spatial calibration settings."""
    from app.main import calibration_mgr
    calibration_mgr.update_bounds(req.x_min, req.x_max, req.y_min, req.y_max)
    calibration_mgr.deadzone_bottom = req.deadzone_bottom
    calibration_mgr.sensitivity = req.sensitivity
    calibration_mgr.mirrored = req.mirrored
    CalibrationRepository.save(calibration_mgr.to_dict())
    return {"success": True, "calibration": calibration_mgr.to_dict()}


@router.get("/presets")
def get_presets():
    """List MotionScore AI kinetic presets."""
    return {"presets": MOTIONSCORE_PRESETS}


@router.post("/visionlab/evaluate")
def run_visionlab_evaluation():
    """Run empirical VisionLab benchmark and return confusion matrix."""
    from app.main import visionlab_evaluator
    if not visionlab_evaluator:
        raise HTTPException(status_code=500, detail="VisionLab evaluator not initialized")
    report = visionlab_evaluator.run_benchmark()
    return report


@router.post("/visionlab/sample")
def add_gesture_sample(req: GestureSampleRequest):
    """Save an empirical gesture sample from live camera tracking."""
    from app.main import gesture_classifier
    sample_id = GestureSampleRepository.add_sample(req.label, req.landmarks)
    if gesture_classifier:
        gesture_classifier.add_sample(req.label, req.landmarks)
    return {"success": True, "sample_id": sample_id}


@router.post("/camera/reopen")
def reopen_camera():
    """Re-probe and open physical camera."""
    from app.main import camera_manager
    if not camera_manager:
        raise HTTPException(status_code=500, detail="Camera manager not initialized")
    success = camera_manager.reopen()
    return {"success": success, "camera_status": camera_manager.get_status()}


@router.get("/download/zip")
def download_project_zip():
    """Download complete updated project as a ZIP archive."""
    import zipfile
    from app.config import BASE_DIR, DATA_DIR
    zip_path = DATA_DIR / "airwave-ai-studio.zip"
    if not zip_path.exists():
        with zipfile.ZipFile(str(zip_path), "w", zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(str(BASE_DIR)):
                dirs[:] = [d for d in dirs if d not in {".git", "venv", ".venv", "__pycache__", ".backup_checkpoint", "recordings"}]
                for file in files:
                    if file.endswith((".pyc", ".db-journal")) or file == "airwave-ai-studio.zip":
                        continue
                    full_p = Path(root) / file
                    rel_p = full_p.relative_to(BASE_DIR)
                    zf.write(full_p, arcname=str(rel_p))
    return FileResponse(
        str(zip_path),
        media_type="application/zip",
        filename="airwave-ai-studio.zip"
    )
