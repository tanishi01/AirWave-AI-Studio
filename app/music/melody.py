"""AIRWAVE AI - Music Theory: Melody Generation & Practice Mode

Generates motifs, arpeggios, and beginner practice exercises.
Includes interactive exercise scoring to compare player notes against target sequences.
"""

from typing import List, Dict, Optional
import random
from app.music.scales import get_scale_notes, midi_to_note_info, note_name_to_midi

# Built-in practice exercises for learning mode
PRACTICE_EXERCISES: List[Dict[str, any]] = [
    {
        "id": "scale_ascent_c_major",
        "title": "C Major Scale Ascending",
        "difficulty": "Beginner",
        "description": "Move your hand steadily from left to right across the lower white keys.",
        "target_notes": [
            {"note": "C4", "midi": 60, "duration": 0.5},
            {"note": "D4", "midi": 62, "duration": 0.5},
            {"note": "E4", "midi": 64, "duration": 0.5},
            {"note": "F4", "midi": 65, "duration": 0.5},
            {"note": "G4", "midi": 67, "duration": 0.5},
            {"note": "A4", "midi": 69, "duration": 0.5},
            {"note": "B4", "midi": 71, "duration": 0.5},
            {"note": "C5", "midi": 72, "duration": 1.0},
        ],
    },
    {
        "id": "triad_arpeggio_c",
        "title": "C Major Triad Arpeggio",
        "difficulty": "Beginner",
        "description": "Skip keys cleanly: C - E - G - C. Practice precise fingertip positioning.",
        "target_notes": [
            {"note": "C4", "midi": 60, "duration": 0.6},
            {"note": "E4", "midi": 64, "duration": 0.6},
            {"note": "G4", "midi": 67, "duration": 0.6},
            {"note": "C5", "midi": 72, "duration": 1.0},
            {"note": "G4", "midi": 67, "duration": 0.6},
            {"note": "E4", "midi": 64, "duration": 0.6},
            {"note": "C4", "midi": 60, "duration": 1.0},
        ],
    },
    {
        "id": "ode_to_joy",
        "title": "Theme from Beethoven's 9th (Ode to Joy)",
        "difficulty": "Intermediate",
        "description": "A timeless melody that develops smooth horizontal hand motion.",
        "target_notes": [
            {"note": "E4", "midi": 64, "duration": 0.5},
            {"note": "E4", "midi": 64, "duration": 0.5},
            {"note": "F4", "midi": 65, "duration": 0.5},
            {"note": "G4", "midi": 67, "duration": 0.5},
            {"note": "G4", "midi": 67, "duration": 0.5},
            {"note": "F4", "midi": 65, "duration": 0.5},
            {"note": "E4", "midi": 64, "duration": 0.5},
            {"note": "D4", "midi": 62, "duration": 0.5},
            {"note": "C4", "midi": 60, "duration": 0.5},
            {"note": "C4", "midi": 60, "duration": 0.5},
            {"note": "D4", "midi": 62, "duration": 0.5},
            {"note": "E4", "midi": 64, "duration": 0.5},
            {"note": "E4", "midi": 64, "duration": 0.75},
            {"note": "D4", "midi": 62, "duration": 0.25},
            {"note": "D4", "midi": 62, "duration": 1.0},
        ],
    },
    {
        "id": "pentatonic_drift",
        "title": "A Minor Pentatonic Drift",
        "difficulty": "Intermediate",
        "description": "Ideal for gesture theremin and ambient air piano playing.",
        "target_notes": [
            {"note": "A3", "midi": 57, "duration": 0.8},
            {"note": "C4", "midi": 60, "duration": 0.8},
            {"note": "D4", "midi": 62, "duration": 0.8},
            {"note": "E4", "midi": 64, "duration": 0.8},
            {"note": "G4", "midi": 67, "duration": 0.8},
            {"note": "A4", "midi": 69, "duration": 1.2},
        ],
    },
]


def generate_melody_motif(
    root: str = "C",
    scale_type: str = "major",
    length: int = 8,
    start_octave: int = 4,
    contour: str = "wave",  # 'wave', 'ascending', 'descending', 'arch'
    seed: Optional[int] = None,
) -> Dict[str, any]:
    """Generate a coherent musical melody motif based on scale and contour rules."""
    rng = random.Random(seed)
    scale_notes = get_scale_notes(root, scale_type, start_octave=start_octave, num_octaves=2)
    if not scale_notes:
        return {"notes": []}

    num_notes_in_scale = len(scale_notes)
    center_idx = num_notes_in_scale // 3

    indices = []
    current_idx = center_idx

    for step in range(length):
        if contour == "ascending":
            delta = rng.choice([0, 1, 1, 2])
            current_idx = min(num_notes_in_scale - 1, current_idx + delta)
        elif contour == "descending":
            delta = rng.choice([0, 1, 1, 2])
            current_idx = max(0, current_idx - delta)
        elif contour == "arch":
            if step < length // 2:
                delta = rng.choice([1, 2])
                current_idx = min(num_notes_in_scale - 1, current_idx + delta)
            else:
                delta = rng.choice([1, 2])
                current_idx = max(0, current_idx - delta)
        else:  # wave / balanced
            delta = rng.choice([-2, -1, -1, 0, 1, 1, 2])
            current_idx = max(0, min(num_notes_in_scale - 1, current_idx + delta))

        indices.append(current_idx)

    # Durations in seconds (e.g. 0.5 for quarter note at 120bpm)
    durations = [0.5] * length
    durations[-1] = 1.0  # Prolong final note

    melody = []
    for i, idx in enumerate(indices):
        info = scale_notes[idx]
        melody.append({
            "step": i + 1,
            "midi": info["midi"],
            "name": info["name"],
            "freq": info["freq"],
            "duration": durations[i],
        })

    return {
        "root": root,
        "scale": scale_type,
        "contour": contour,
        "length": length,
        "notes": melody,
    }


def score_practice_attempt(expected_midis: List[int], played_midis: List[int]) -> Dict[str, any]:
    """
    Score a user's practice attempt against target sequence.
    Returns accuracy percentage, matches, missed notes, and feedback.
    """
    if not expected_midis:
        return {"accuracy": 100.0, "score": 100, "feedback": "Exercise complete!"}
    if not played_midis:
        return {"accuracy": 0.0, "score": 0, "feedback": "No notes detected yet. Try playing the keys!"}

    # Compute Longest Common Subsequence (LCS) to allow for skipped notes
    m, n = len(expected_midis), len(played_midis)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if expected_midis[i - 1] == played_midis[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    correct_count = dp[m][n]

    accuracy = (correct_count / len(expected_midis)) * 100.0
    if accuracy >= 90.0:
        feedback = "Exceptional performance! Accurate and steady."
    elif accuracy >= 70.0:
        feedback = "Great job! A few notes were skipped or rushed."
    elif accuracy >= 40.0:
        feedback = "Good progress! Take it slower and aim for clean key triggers."
    else:
        feedback = "Keep practicing! Use the on-screen visual keyboard guide."

    return {
        "accuracy": round(accuracy, 1),
        "target_count": len(expected_midis),
        "correct_count": correct_count,
        "played_count": len(played_midis),
        "feedback": feedback,
    }
