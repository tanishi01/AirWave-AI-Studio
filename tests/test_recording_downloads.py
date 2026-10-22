"""Focused tests for WAV and MIDI download endpoints."""

import os
import wave
from array import array

import mido
import pytest

from app.api import routes


@pytest.fixture
def saved_recording(monkeypatch):
    recording = {
        "id": "recording-with-saved-events",
        "name": "Saved Performance",
        "events": [
            {"type": "note_on", "note": 60, "velocity": 0.8, "timestamp": 0.05},
            {"type": "note_off", "note": 60, "timestamp": 0.35},
        ],
        "wav_path": "",
        "midi_path": "",
    }
    monkeypatch.setattr(
        routes.RecordingRepository,
        "get_by_id",
        staticmethod(lambda _rec_id: recording),
    )
    return recording


def test_wav_download_renders_and_returns_playable_audio(saved_recording, monkeypatch):
    exported_events = []

    def write_wav(events, output_path):
        exported_events.extend(events)
        with wave.open(output_path, "wb") as wav_file:
            wav_file.setnchannels(2)
            wav_file.setsampwidth(2)
            wav_file.setframerate(44100)
            wav_file.writeframes(array("h", [1000, -1000] * 32).tobytes())
        return True

    monkeypatch.setattr(routes, "export_session_to_wav", write_wav)
    response = routes.download_wav(saved_recording["id"])
    try:
        with wave.open(response.path, "rb") as wav_file:
            assert (wav_file.getnchannels(), wav_file.getsampwidth(), wav_file.getframerate()) == (2, 2, 44100)
            assert wav_file.getnframes() > 0
        assert exported_events == saved_recording["events"]
        assert saved_recording["wav_path"] == ""
    finally:
        os.remove(response.path)


def test_midi_download_renders_and_returns_valid_file(saved_recording, monkeypatch):
    exported_events = []

    def write_midi(events, output_path):
        exported_events.extend(events)
        midi_file = mido.MidiFile()
        track = mido.MidiTrack()
        midi_file.tracks.append(track)
        track.append(mido.Message("note_on", note=60, velocity=100, time=0))
        track.append(mido.Message("note_off", note=60, velocity=0, time=240))
        midi_file.save(output_path)
        return True

    monkeypatch.setattr(routes, "export_session_to_midi_file", write_midi)
    response = routes.download_midi(saved_recording["id"])
    try:
        midi_file = mido.MidiFile(response.path)
        messages = [message for track in midi_file.tracks for message in track if message.type in {"note_on", "note_off"}]
        assert [message.type for message in messages] == ["note_on", "note_off"]
        assert messages[0].note == 60
        assert exported_events == saved_recording["events"]
        assert saved_recording["midi_path"] == ""
    finally:
        os.remove(response.path)
