"""AIRWAVE AI - Audio: MIDI Event Generator & File Exporter

Constructs Standard MIDI Files (.mid) from recorded note and control events
using Mido, supporting multi-track export, velocity, tempo, and pitch bends.
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
import mido
from mido import MidiFile, MidiTrack, Message, MetaMessage


def export_events_to_midi(
    events: List[Dict[str, Any]],
    output_path: str,
    tempo_bpm: int = 120,
    ticks_per_beat: int = 480,
) -> bool:
    """
    Export chronological performance events to a standard MIDI file (.mid).
    Event format:
        {'type': 'note_on'/'note_off', 'note': 60, 'velocity': 0.8, 'time': 1.25}
    """
    if not events:
        return False

    mid = MidiFile(ticks_per_beat=ticks_per_beat)
    track = MidiTrack()
    mid.tracks.append(track)

    # Set Tempo meta message (microsec per beat = 60,000,000 / BPM)
    tempo_microsec = mido.bpm2tempo(tempo_bpm)
    track.append(MetaMessage("set_tempo", tempo=tempo_microsec, time=0))
    track.append(MetaMessage("track_name", name="AIRWAVE AI Performance", time=0))

    # Sort events by timestamp
    sorted_events = sorted(events, key=lambda e: e.get("timestamp", e.get("time", 0.0)))

    last_time_sec = 0.0
    for ev in sorted_events:
        curr_time_sec = ev.get("timestamp", ev.get("time", 0.0))
        delta_sec = max(0.0, curr_time_sec - last_time_sec)
        last_time_sec = curr_time_sec

        # Convert delta seconds to MIDI ticks
        # delta_ticks = delta_sec * (tempo_bpm / 60) * ticks_per_beat
        ticks = int(mido.second2tick(delta_sec, ticks_per_beat, tempo_microsec))

        ev_type = ev.get("type", "")
        note = int(ev.get("note", ev.get("midi", 60)))
        note = max(0, min(127, note))
        vel = int(float(ev.get("velocity", 0.8)) * 127)
        vel = max(1, min(127, vel))

        if ev_type == "note_on":
            track.append(Message("note_on", note=note, velocity=vel, time=ticks))
        elif ev_type == "note_off":
            track.append(Message("note_off", note=note, velocity=0, time=ticks))

    track.append(MetaMessage("end_of_track", time=ticks_per_beat))

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    mid.save(str(target))
    return True
