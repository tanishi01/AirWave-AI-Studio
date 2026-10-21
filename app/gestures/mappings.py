"""AIRWAVE AI - Gestures: Gesture Mappings & Action Engine

Binds recognized gestures to instrument operations in Air Piano,
Gesture Theremin, and MotionScore modes with configurable mapping tables.
"""

from typing import Dict, Any, Optional

DEFAULT_PIANO_MAPPINGS = {
    "open_palm": "sustain_toggle",
    "closed_fist": "mute_all",
    "two_finger": "octave_up",
    "pinch": "play_chord",
    "hand_rotation": "filter_cutoff",
    "finger_spread": "vibrato_depth",
    "index_pointing": "play_note",
}

DEFAULT_THEREMIN_MAPPINGS = {
    "open_palm": "sustain_drone",
    "closed_fist": "mute_theremin",
    "two_finger": "cycle_waveform",
    "pinch": "toggle_quantize",
    "hand_rotation": "filter_resonance",
    "finger_spread": "vibrato_intensity",
    "index_pointing": "continuous_pitch",
}


class GestureMappingEngine:
    """Dispatches recognized gestures to instrument action hooks."""

    def __init__(self):
        self.piano_mappings: Dict[str, str] = DEFAULT_PIANO_MAPPINGS.copy()
        self.theremin_mappings: Dict[str, str] = DEFAULT_THEREMIN_MAPPINGS.copy()

    def get_action(self, gesture: str, mode: str = "piano") -> Optional[str]:
        """Look up the configured action for a recognized gesture."""
        table = self.piano_mappings if mode == "piano" else self.theremin_mappings
        return table.get(gesture, None)

    def set_mapping(self, gesture: str, action: str, mode: str = "piano"):
        if mode == "piano":
            self.piano_mappings[gesture] = action
        else:
            self.theremin_mappings[gesture] = action

    def get_mappings(self) -> Dict[str, Any]:
        return {
            "piano": self.piano_mappings,
            "theremin": self.theremin_mappings,
        }

    def reset_defaults(self):
        self.piano_mappings = DEFAULT_PIANO_MAPPINGS.copy()
        self.theremin_mappings = DEFAULT_THEREMIN_MAPPINGS.copy()
