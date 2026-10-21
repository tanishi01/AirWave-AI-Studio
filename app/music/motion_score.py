"""AIRWAVE AI - MotionScore AI: Kinetic-to-Musical Intelligence Engine

Extracts physical kinetic metrics from hand tracking:
- Velocity (speed & vector direction)
- Acceleration & Jerk
- Motion Smoothness (spectral arc / derivative variance)
- Hand Separation distance (for 2-hand mode)
- Gesture Hold Duration

Maps kinematics into musical expression parameters across 5 production presets:
1. Ambient Flow
2. Classical Air Piano
3. Synthwave Motion
4. Meditation Theremin
5. Experimental Sound Lab
"""

from typing import Dict, List, Any, Optional, Tuple
import numpy as np
import time
import math


MOTIONSCORE_PRESETS: Dict[str, Dict[str, Any]] = {
    "ambient_flow": {
        "id": "ambient_flow",
        "name": "Ambient Flow",
        "description": "Smooth, expansive atmospheric textures. Low speeds extend reverberant tails; wide finger spread opens cosmic filter sweeps.",
        "mappings": {
            "speed_to": "filter_cutoff",
            "smoothness_to": "reverb_decay",
            "hand_distance_to": "stereo_width",
            "finger_spread_to": "vibrato_depth",
            "stability_to": "drone_sustain",
        },
        "default_scale": "pentatonic_major",
        "waveform": "sine",
        "base_cutoff": 4500.0,
        "max_cutoff": 12000.0,
        "reverb_base": 0.45,
    },
    "classical_air_piano": {
        "id": "classical_air_piano",
        "name": "Classical Air Piano",
        "description": "Authentic piano response. Hand downward velocity directly drives note attack dynamics (velocity); horizontal position selects pitch.",
        "mappings": {
            "speed_to": "note_velocity",
            "vertical_pos_to": "octave_register",
            "finger_spread_to": "legato_pedal",
            "hand_distance_to": "left_right_split",
            "stability_to": "tenuto_hold",
        },
        "default_scale": "major",
        "waveform": "triangle",
        "base_cutoff": 9000.0,
        "max_cutoff": 16000.0,
        "reverb_base": 0.15,
    },
    "synthwave_motion": {
        "id": "synthwave_motion",
        "name": "Synthwave Motion",
        "description": "Retro neon arpeggiator & pulse bass. Fast movements increase resonance; hand rotation injects classic analog pitch drift.",
        "mappings": {
            "speed_to": "arp_tempo",
            "rotation_to": "analog_detune",
            "vertical_pos_to": "filter_resonance",
            "finger_spread_to": "chorus_depth",
            "stability_to": "sub_bass_hold",
        },
        "default_scale": "minor",
        "waveform": "sawtooth",
        "base_cutoff": 2500.0,
        "max_cutoff": 14000.0,
        "reverb_base": 0.3,
    },
    "meditation_theremin": {
        "id": "meditation_theremin",
        "name": "Meditation Theremin",
        "description": "Ethereal, pure healing vibrations. Extremely smooth portamento glides with hand distance controlling subtle binaural beat offsets.",
        "mappings": {
            "horizontal_pos_to": "continuous_pitch",
            "vertical_pos_to": "gentle_amplitude",
            "smoothness_to": "portamento_glide",
            "finger_spread_to": "vocal_formant",
            "hand_distance_to": "binaural_offset",
        },
        "default_scale": "pentatonic_minor",
        "waveform": "sine",
        "base_cutoff": 3500.0,
        "max_cutoff": 8000.0,
        "reverb_base": 0.6,
    },
    "experimental_sound_lab": {
        "id": "experimental_sound_lab",
        "name": "Experimental Sound Lab",
        "description": "Boundary-pushing avant-garde sound design. Jerk and sudden gestures trigger ring-mod grain bursts; stability anchors modular drone clusters.",
        "mappings": {
            "jerk_to": "bitcrush_depth",
            "speed_to": "grain_frequency",
            "rotation_to": "fm_harmonicity",
            "hand_distance_to": "feedback_amount",
            "finger_spread_to": "spectral_freeze",
        },
        "default_scale": "blues",
        "waveform": "square",
        "base_cutoff": 6000.0,
        "max_cutoff": 18000.0,
        "reverb_base": 0.35,
    },
}


class MotionScoreTracker:
    """Calculates kinetic velocity, acceleration, jerk, and smoothness from live landmarks."""

    def __init__(self, history_len: int = 15):
        self.history_len = history_len
        self.pos_history: List[Tuple[float, float, float]] = []  # (x, y, timestamp)
        self.vel_history: List[float] = []
        self.accel_history: List[float] = []

        self.current_speed = 0.0
        self.current_acceleration = 0.0
        self.current_jerk = 0.0
        self.smoothness_score = 1.0
        self.active_preset = "ambient_flow"

    def update(self, primary_tip: Dict[str, float], secondary_hand: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Update tracker with primary hand fingertip and optional second hand data."""
        now = time.time()
        x, y = primary_tip.get("x", 0.5), primary_tip.get("y", 0.5)

        self.pos_history.append((x, y, now))
        if len(self.pos_history) > self.history_len:
            self.pos_history.pop(0)

        # 1. Calculate Velocity & Speed
        if len(self.pos_history) >= 2:
            p1 = self.pos_history[-2]
            p2 = self.pos_history[-1]
            dt = max(0.001, p2[2] - p1[2])
            dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
            speed = dist / dt  # Normalized screen units per second
            self.current_speed = 0.7 * self.current_speed + 0.3 * speed
            self.vel_history.append(self.current_speed)
            if len(self.vel_history) > self.history_len:
                self.vel_history.pop(0)
        else:
            self.current_speed = 0.0

        # 2. Calculate Acceleration
        if len(self.vel_history) >= 2:
            dv = self.vel_history[-1] - self.vel_history[-2]
            dt = max(0.001, self.pos_history[-1][2] - self.pos_history[-2][2])
            accel = dv / dt
            self.current_acceleration = 0.7 * self.current_acceleration + 0.3 * accel
            self.accel_history.append(self.current_acceleration)
            if len(self.accel_history) > self.history_len:
                self.accel_history.pop(0)
        else:
            self.current_acceleration = 0.0

        # 3. Calculate Jerk (derivative of acceleration)
        if len(self.accel_history) >= 2:
            da = self.accel_history[-1] - self.accel_history[-2]
            dt = max(0.001, self.pos_history[-1][2] - self.pos_history[-2][2])
            self.current_jerk = abs(da / dt)
        else:
            self.current_jerk = 0.0

        # 4. Smoothness score (inverse of speed variance)
        if len(self.vel_history) >= 4:
            variance = float(np.var(self.vel_history))
            # Smoothness between 0.0 (erratic/jerky) and 1.0 (glass-smooth)
            self.smoothness_score = 1.0 / (1.0 + variance * 5.0)
        else:
            self.smoothness_score = 1.0

        # 5. Hand separation (if two hands detected)
        hand_distance = 0.5
        if secondary_hand and "primary_tip" in secondary_hand:
            s_tip = secondary_hand["primary_tip"]
            hand_distance = math.hypot(x - s_tip["x"], y - s_tip["y"])

        # Compute expressive musical parameters based on preset
        preset = MOTIONSCORE_PRESETS.get(self.active_preset, MOTIONSCORE_PRESETS["ambient_flow"])
        norm_speed = min(1.0, self.current_speed / 2.0)

        # Dynamic filter cutoff
        filter_cutoff = preset["base_cutoff"] + norm_speed * (preset["max_cutoff"] - preset["base_cutoff"])
        # Velocity / Dynamics
        dynamics = 0.3 + 0.7 * norm_speed
        # Stereo width
        stereo_width = min(1.0, hand_distance * 1.5)
        # Reverb depth modulated by smoothness
        reverb_depth = min(0.85, preset["reverb_base"] + (self.smoothness_score * 0.25))

        return {
            "preset": preset["id"],
            "preset_name": preset["name"],
            "speed": round(float(self.current_speed), 3),
            "normalized_speed": round(float(norm_speed), 3),
            "acceleration": round(float(self.current_acceleration), 3),
            "jerk": round(float(self.current_jerk), 2),
            "smoothness": round(float(self.smoothness_score), 3),
            "hand_distance": round(float(hand_distance), 3),
            "expressive_controls": {
                "filter_cutoff_hz": round(float(filter_cutoff), 1),
                "dynamics_velocity": round(float(dynamics), 2),
                "stereo_width": round(float(stereo_width), 2),
                "reverb_depth": round(float(reverb_depth), 2),
                "is_stable": bool(norm_speed < 0.08),
            },
        }

    def set_preset(self, preset_id: str) -> bool:
        if preset_id in MOTIONSCORE_PRESETS:
            self.active_preset = preset_id
            return True
        return False
