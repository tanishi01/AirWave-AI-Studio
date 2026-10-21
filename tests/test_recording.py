"""AIRWAVE AI - Unit Tests: Recording, Playback & File Export (WAV / MIDI)
"""

import pytest
import os
from pathlib import Path
from app.recording.recorder import SessionRecorder
from app.recording.playback import PlaybackEngine
from app.recording.export import export_session_to_wav, export_session_to_midi_file
from app.storage.database import init_database
from app.storage.repositories import RecordingRepository


@pytest.fixture(autouse=True)
def setup_db():
    init_database()


def test_session_recorder_workflow():
    recorder = SessionRecorder()
    assert recorder.state == SessionRecorder.STATE_IDLE

    # Start
    session_id = recorder.start_recording(session_name="Test Session", mode="piano")
    assert recorder.state == SessionRecorder.STATE_RECORDING

    # Record events
    recorder.record_event("note_on", {"note": 60, "velocity": 0.8})
    recorder.record_event("note_off", {"note": 60})

    # Status
    status = recorder.get_status()
    assert status["event_count"] == 2

    # Stop
    summary = recorder.stop_recording()
    assert summary["id"] == session_id
    assert summary["event_count"] == 2
    assert recorder.state == SessionRecorder.STATE_IDLE


def test_wav_and_midi_export(tmp_path):
    events = [
        {"type": "note_on", "note": 60, "velocity": 0.8, "timestamp": 0.1},
        {"type": "note_off", "note": 60, "timestamp": 0.5},
        {"type": "note_on", "note": 64, "velocity": 0.8, "timestamp": 0.6},
        {"type": "note_off", "note": 64, "timestamp": 0.9},
    ]

    wav_file = str(tmp_path / "test_performance.wav")
    midi_file = str(tmp_path / "test_performance.mid")

    # Export WAV
    wav_ok = export_session_to_wav(events, wav_file)
    assert wav_ok is True
    assert os.path.exists(wav_file)
    assert os.path.getsize(wav_file) > 1000

    # Export MIDI
    midi_ok = export_session_to_midi_file(events, midi_file)
    assert midi_ok is True
    assert os.path.exists(midi_file)
    assert os.path.getsize(midi_file) > 50


def test_recording_repository_crud():
    sample_rec = {
        "id": "test_rec_123",
        "name": "Integration Test Song",
        "instrument": "piano",
        "duration": 4.5,
        "events": [{"type": "note_on", "note": 60, "timestamp": 0.5}],
    }

    # Save
    saved_id = RecordingRepository.save(sample_rec)
    assert saved_id == "test_rec_123"

    # Get by id
    fetched = RecordingRepository.get_by_id("test_rec_123")
    assert fetched is not None
    assert fetched["name"] == "Integration Test Song"
    assert len(fetched["events"]) == 1

    # Rename
    renamed = RecordingRepository.rename("test_rec_123", "Renamed Song")
    assert renamed is True

    # Delete
    deleted = RecordingRepository.delete("test_rec_123")
    assert deleted is True
    assert RecordingRepository.get_by_id("test_rec_123") is None
