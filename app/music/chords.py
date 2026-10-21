"""AIRWAVE AI - Music Theory: Chords and Progressions

Provides chord construction, diatonic chord progressions, voice leading,
and chord-recommendation logic for the AI Music Copilot and Air Piano chord mode.
"""

from typing import List, Dict, Tuple
from app.music.scales import NOTE_NAMES, note_name_to_midi, midi_to_note_info, SCALE_INTERVALS

# Chord intervals relative to root
CHORD_TYPES: Dict[str, List[int]] = {
    "maj": [0, 4, 7],
    "min": [0, 3, 7],
    "dim": [0, 3, 6],
    "aug": [0, 4, 8],
    "sus2": [0, 2, 7],
    "sus4": [0, 5, 7],
    "maj7": [0, 4, 7, 11],
    "min7": [0, 3, 7, 10],
    "7": [0, 4, 7, 10],  # Dominant 7th
    "dim7": [0, 3, 6, 9],
    "m7b5": [0, 3, 6, 10],  # Half-diminished
    "add9": [0, 4, 7, 14],
}

# Diatonic triad qualities in major scale: I, ii, iii, IV, V, vi, vii°
MAJOR_DIATONIC_TRIADS = ["maj", "min", "min", "maj", "maj", "min", "dim"]
MINOR_DIATONIC_TRIADS = ["min", "dim", "maj", "min", "min", "maj", "maj"]

# Famous chord progressions (by scale degree index 0-based)
PROGRESSION_PRESETS: Dict[str, Dict[str, any]] = {
    "pop_epic": {
        "name": "Pop / Epic Progression (I - V - vi - IV)",
        "degrees": [0, 4, 5, 3],
        "description": "The quintessential uplifting progression used in hundreds of hit songs.",
    },
    "doo_wop": {
        "name": "50s / Doo-Wop (I - vi - IV - V)",
        "degrees": [0, 5, 3, 4],
        "description": "Nostalgic, warm, classic ballad progression.",
    },
    "jazz_251": {
        "name": "Jazz Standard (ii - V - I)",
        "degrees": [1, 4, 0],
        "description": "The foundation of jazz harmony and smooth voice leading.",
    },
    "minor_emotional": {
        "name": "Emotional Minor (i - VI - III - VII)",
        "degrees": [0, 5, 2, 6],
        "description": "Cinematic, dramatic, dark, and heroic.",
    },
    "synthwave_retro": {
        "name": "Synthwave Cyber (i - VII - v - VI)",
        "degrees": [0, 6, 4, 5],
        "description": "Moody, nostalgic neon cyberpunk atmosphere.",
    },
    "ambient_calm": {
        "name": "Ambient Meditation (I - IV - I - V)",
        "degrees": [0, 3, 0, 4],
        "description": "Spacious, gentle, meditative harmonic movement.",
    },
}


def get_chord_notes(root: str, chord_type: str = "maj", octave: int = 4) -> List[Dict[str, any]]:
    """Return note info dicts for each note in the chord."""
    type_norm = chord_type.lower()
    intervals = CHORD_TYPES.get(type_norm, CHORD_TYPES["maj"])
    root_midi = note_name_to_midi(root, octave)
    notes = []
    for intv in intervals:
        notes.append(midi_to_note_info(root_midi + intv))
    return notes


def get_diatonic_chords(root: str = "C", scale_type: str = "major", octave: int = 4) -> List[Dict[str, any]]:
    """Get the 7 diatonic chords built on each scale degree."""
    is_major = scale_type.lower() == "major"
    scale_intervals = SCALE_INTERVALS["major" if is_major else "minor"]
    qualities = MAJOR_DIATONIC_TRIADS if is_major else MINOR_DIATONIC_TRIADS
    root_midi = note_name_to_midi(root, octave)

    chords = []
    degree_names = ["I", "ii", "iii", "IV", "V", "vi", "vii°"] if is_major else ["i", "ii°", "III", "iv", "v", "VI", "VII"]

    for i in range(len(scale_intervals)):
        deg_root_midi = root_midi + scale_intervals[i]
        deg_info = midi_to_note_info(deg_root_midi)
        q = qualities[i]
        chord_notes = get_chord_notes(deg_info["pitch_class"], q, octave)
        chord_symbol = f"{deg_info['pitch_class']}{'' if q == 'maj' else 'm' if q == 'min' else 'dim'}"
        chords.append({
            "degree": degree_names[i],
            "degree_index": i,
            "root": deg_info["pitch_class"],
            "quality": q,
            "symbol": chord_symbol,
            "notes": [n["name"] for n in chord_notes],
            "midi_notes": [n["midi"] for n in chord_notes],
        })
    return chords


def generate_progression(preset_key: str, root: str = "C", scale_type: str = "major", octave: int = 4) -> Dict[str, any]:
    """Generate chord sequence for a given progression preset."""
    if preset_key not in PROGRESSION_PRESETS:
        preset_key = "pop_epic"
    preset = PROGRESSION_PRESETS[preset_key]
    all_diatonic = get_diatonic_chords(root, scale_type, octave)

    progression_chords = []
    for deg in preset["degrees"]:
        deg_idx = deg % len(all_diatonic)
        progression_chords.append(all_diatonic[deg_idx])

    return {
        "preset_id": preset_key,
        "name": preset["name"],
        "description": preset["description"],
        "root": root,
        "scale": scale_type,
        "chords": progression_chords,
    }
