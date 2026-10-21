"""AIRWAVE AI - Music Theory: Scales, Notes, and Quantization

Handles note-to-frequency conversions, scale definitions, quantization,
transposition, and key classifications.
"""

from typing import List, Dict, Optional, Tuple
import math

# Reference pitch: A4 = 440 Hz (MIDI 69)
A4_FREQ = 440.0
A4_MIDI = 69

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTE_FLAT_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

# Scale intervals relative to root (in semitones)
SCALE_INTERVALS: Dict[str, List[int]] = {
    "chromatic": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    "major": [0, 2, 4, 5, 7, 9, 11],
    "minor": [0, 2, 3, 5, 7, 8, 10],  # Natural minor
    "harmonic_minor": [0, 2, 3, 5, 7, 8, 11],
    "melodic_minor": [0, 2, 3, 5, 7, 9, 11],
    "pentatonic_major": [0, 2, 4, 7, 9],
    "pentatonic_minor": [0, 3, 5, 7, 10],
    "blues": [0, 3, 5, 6, 7, 10],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "mixolydian": [0, 2, 4, 5, 7, 9, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "locrian": [0, 1, 3, 5, 6, 8, 10],
    "whole_tone": [0, 2, 4, 6, 8, 10],
}


def midi_to_freq(midi_note: int) -> float:
    """Convert MIDI note number (0-127) to frequency in Hertz."""
    return A4_FREQ * (2.0 ** ((midi_note - A4_MIDI) / 12.0))


def freq_to_midi(freq: float) -> int:
    """Convert frequency in Hertz to closest integer MIDI note number."""
    if freq <= 0:
        return 0
    midi = round(A4_MIDI + 12.0 * math.log2(freq / A4_FREQ))
    return max(0, min(127, int(midi)))


def note_name_to_midi(note_name: str, octave: int = 4) -> int:
    """Convert note name (e.g. 'C', 'F#', 'Bb') and octave to MIDI note number."""
    cleaned = note_name.strip()
    if not cleaned:
        raise ValueError("Note name cannot be empty")

    # Canonical note spellings like C, D#, Eb, F♭, etc.
    root = cleaned[0].upper()
    accidental = cleaned[1:] if len(cleaned) > 1 else ""

    if len(accidental) > 1:
        # Reject multi-character accidentals such as 'C##' or 'Bbb'.
        raise ValueError(f"Invalid note name: {note_name!r}")

    if root not in ["C", "D", "E", "F", "G", "A", "B"]:
        raise ValueError(f"Invalid note letter: {root}")

    normalized_accidental = accidental.replace("♯", "#").replace("♭", "b")
    if normalized_accidental not in ("", "#", "b"):
        raise ValueError(f"Invalid note accidental: {accidental!r}")

    semitone = NOTE_NAMES.index(root)
    if normalized_accidental == "#":
        semitone = (semitone + 1) % 12
    elif normalized_accidental == "b":
        semitone = (semitone - 1) % 12

    # C-1 is MIDI 0, C4 is MIDI 60
    return (octave + 1) * 12 + semitone


def midi_to_note_info(midi_note: int) -> Dict[str, any]:
    """Get full metadata for a MIDI note: name, octave, freq, is_black."""
    semitone = midi_note % 12
    octave = (midi_note // 12) - 1
    name = NOTE_NAMES[semitone]
    is_black = "#" in name
    freq = midi_to_freq(midi_note)
    return {
        "midi": midi_note,
        "name": f"{name}{octave}",
        "pitch_class": name,
        "octave": octave,
        "is_black": is_black,
        "freq": round(freq, 2),
    }


def get_scale_notes(root: str = "C", scale_type: str = "major", start_octave: int = 3, num_octaves: int = 2) -> List[Dict[str, any]]:
    """Return all notes in a specific scale across given octaves."""
    scale_type_norm = scale_type.lower().replace(" ", "_")
    if scale_type_norm not in SCALE_INTERVALS:
        scale_type_norm = "major"
    intervals = SCALE_INTERVALS[scale_type_norm]

    root_midi_base = note_name_to_midi(root, octave=start_octave)
    root_class = root_midi_base % 12

    notes = []
    for oct_idx in range(num_octaves):
        base_octave_midi = (start_octave + oct_idx + 1) * 12 + root_class
        for interval in intervals:
            midi_num = base_octave_midi + interval
            if 0 <= midi_num <= 127:
                notes.append(midi_to_note_info(midi_num))
    # Deduplicate while preserving order
    seen = set()
    deduped = []
    for n in notes:
        if n["midi"] not in seen:
            seen.add(n["midi"])
            deduped.append(n)
    return deduped


def quantize_to_scale(midi_val: float, root: str = "C", scale_type: str = "major") -> int:
    """Quantize a continuous or unconstrained MIDI note value to the nearest note in the given scale."""
    scale_type_norm = scale_type.lower().replace(" ", "_")
    if scale_type_norm not in SCALE_INTERVALS:
        scale_type_norm = "major"
    intervals = set(SCALE_INTERVALS[scale_type_norm])

    # Root semitone class
    root_midi = note_name_to_midi(root, 4)
    root_class = root_midi % 12

    rounded_midi = round(midi_val)
    best_midi = rounded_midi
    min_dist = 999.0

    # Search within +/- 6 semitones
    for candidate in range(rounded_midi - 6, rounded_midi + 7):
        rel_semitone = (candidate - root_class) % 12
        if rel_semitone in intervals:
            dist = abs(candidate - midi_val)
            if dist < min_dist:
                min_dist = dist
                best_midi = candidate
    return max(0, min(127, best_midi))


def get_keyboard_layout(start_midi: int = 48, num_keys: int = 25) -> List[Dict[str, any]]:
    """
    Generate keyboard layout data with white and black key positions.
    Useful for Air Piano rendering and coordinate mapping.
    """
    if num_keys <= 0:
        return []

    keys = []
    white_key_index = 0

    for i in range(num_keys):
        m = start_midi + i
        info = midi_to_note_info(m)
        if not info["is_black"]:
            info["key_type"] = "white"
            info["layout_index"] = white_key_index
            white_key_index += 1
        else:
            info["key_type"] = "black"
            # Black key sits between preceding white key and current white key
            info["layout_index"] = white_key_index - 0.5
        keys.append(info)

    total_white_keys = white_key_index
    if total_white_keys == 0:
        return keys

    for k in keys:
        if k["key_type"] == "white":
            k["x_start"] = k["layout_index"] / total_white_keys
            k["x_end"] = (k["layout_index"] + 1) / total_white_keys
            k["width"] = 1.0 / total_white_keys
        else:
            center = (k["layout_index"] + 0.5) / total_white_keys
            width = (1.0 / total_white_keys) * 0.6
            k["x_start"] = center - (width / 2.0)
            k["x_end"] = center + (width / 2.0)
            k["width"] = width

    return keys


def get_keyboard_key_at_x(
    keys_layout: List[Dict[str, any]], normalized_x: float
) -> Optional[Dict[str, any]]:
    """Return the key at a normalized horizontal position, prioritizing black keys."""
    for key_type in ("black", "white"):
        for key in keys_layout:
            if key["key_type"] == key_type and key["x_start"] <= normalized_x <= key["x_end"]:
                return key
    return None


def get_piano_hover_and_target(
    keys_layout: List[Dict[str, any]],
    normalized_x: float,
    in_playing_area: bool,
    is_muted: bool,
    pinch_active: bool,
) -> Tuple[Optional[Dict[str, any]], Optional[Dict[str, any]]]:
    """Resolve one per-frame piano hit for preview and optional pinch note targeting."""
    hover_key = (
        get_keyboard_key_at_x(keys_layout, normalized_x)
        if in_playing_area and not is_muted
        else None
    )
    target_key = hover_key if pinch_active else None
    return hover_key, target_key
