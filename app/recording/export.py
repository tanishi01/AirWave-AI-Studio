"""AIRWAVE AI - Recording: Audio & MIDI Exporter

Exports recorded sessions into standard WAV audio files (44.1kHz 16-bit stereo)
and Standard MIDI Files (.mid).
"""

from typing import List, Dict, Any
from pathlib import Path
import wave
import numpy as np

from app.audio.synthesizer import AudioSynthesizer
from app.audio.midi import export_events_to_midi
from app.config import settings


def export_session_to_wav(
    events: List[Dict[str, Any]],
    output_path: str,
    sample_rate: int = 44100,
) -> bool:
    """
    Offline render of recorded session events to uncompressed 16-bit stereo WAV.
    """
    if not events:
        return False

    sorted_events = sorted(events, key=lambda e: e.get("timestamp", 0.0))
    total_duration = sorted_events[-1].get("timestamp", 0.0) + 1.5  # 1.5s release ring-out
    total_samples = int(total_duration * sample_rate)

    synth = AudioSynthesizer(sample_rate=sample_rate, master_volume=0.85)

    block_size = 512
    num_blocks = int(np.ceil(total_samples / block_size))

    rendered_audio = []
    event_idx = 0

    for b in range(num_blocks):
        block_time_start = (b * block_size) / sample_rate
        block_time_end = ((b + 1) * block_size) / sample_rate

        # Dispatch events that occur in this time window
        while event_idx < len(sorted_events):
            ev = sorted_events[event_idx]
            ev_time = ev.get("timestamp", 0.0)
            if ev_time <= block_time_end:
                ev_type = ev.get("type", "")
                if ev_type == "note_on":
                    synth.note_on(int(ev.get("note", 60)), float(ev.get("velocity", 0.8)))
                elif ev_type == "note_off":
                    synth.note_off(int(ev.get("note", 60)))
                elif ev_type == "theremin_update":
                    synth.update_theremin(
                        freq=float(ev.get("freq", 440.0)),
                        amplitude=float(ev.get("amplitude", 0.5)),
                        is_muted=bool(ev.get("is_muted", False)),
                    )
                event_idx += 1
            else:
                break

        # Render block
        stereo_block = synth.render_next_block(block_size)
        rendered_audio.append(stereo_block)

    full_stereo = np.vstack(rendered_audio)[:total_samples]
    # Convert float32 to int16
    pcm16 = (full_stereo * 32767.0).astype(np.int16)

    target_file = Path(output_path)
    target_file.parent.mkdir(parents=True, exist_ok=True)

    with wave.open(str(target_file), "wb") as wav_file:
        wav_file.setnchannels(2)
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm16.tobytes())

    return True


def export_session_to_midi_file(events: List[Dict[str, Any]], output_path: str, tempo_bpm: int = 120) -> bool:
    """Wrapper to export session events to MIDI."""
    return export_events_to_midi(events, output_path, tempo_bpm=tempo_bpm)
