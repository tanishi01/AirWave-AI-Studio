"""AIRWAVE AI - Gestures: Gesture Recognizer and State Machine

Recognizes seven meaningful musical gestures:
1. Open Palm (sustain / pause)
2. Closed Fist (mute / stop)
3. Index Pointing (play note / theremin cursor)
4. Two-Finger / Peace (switch mode / octave change)
5. Pinch (activate / trigger selection)
6. Hand Rotation (adjust timbre / filter cutoff)
7. Finger Spread (vibrato / modulation depth)

Includes temporal debounce, confidence scoring, and cooldown tracking.
"""

from typing import List, Dict, Any, Optional, Tuple
import time
import numpy as np

from app.gestures.features import extract_gesture_features
from app.vision.landmarks import (
    WRIST, THUMB_TIP, INDEX_TIP, INDEX_PIP, MIDDLE_TIP, MIDDLE_PIP,
    RING_TIP, RING_PIP, PINKY_TIP, PINKY_PIP,
    euclidean_distance_2d, get_hand_scale
)


def resolve_piano_gesture(gesture: str, features: Dict[str, Any]) -> str:
    """Give a validated piano pinch precedence without changing shared gesture state."""
    return "pinch" if features.get("pinch_active", False) else gesture


class GestureRecognizer:
    """Robust rule-based and temporal gesture recognizer."""

    def __init__(self, debounce_frames: int = 3, cooldown_sec: float = 0.4):
        self.debounce_frames = debounce_frames
        self.cooldown_sec = cooldown_sec

        # State tracking
        self.candidate_gesture = "neutral"
        self.candidate_count = 0
        self.current_gesture = "neutral"
        self.current_confidence = 0.0
        self.gesture_start_time = time.time()
        self.last_trigger_times: Dict[str, float] = {}

    def recognize(self, landmarks: List[Dict[str, float]], hand_label: str = "Right") -> Dict[str, Any]:
        """
        Evaluate landmarks and return the debounced gesture with confidence and timing.
        """
        now = time.time()
        if len(landmarks) < 21:
            return self._create_result("neutral", 0.0, False)

        features = extract_gesture_features(landmarks)
        scale = get_hand_scale(landmarks)

        # Feature unpacking
        ext_thumb, ext_index, ext_middle, ext_ring, ext_pinky = features[0:5]
        pinch_dist = features[5]
        spread_val = features[6]
        norm_rot = abs(features[7])  # 0 is vertical, ~0.5 is horizontal

        # Determine instantaneous gesture & raw confidence
        raw_gesture = "neutral"
        raw_conf = 0.5

        # 1. Closed Fist: All fingers curled in (ext < 0.25)
        if ext_index < 0.25 and ext_middle < 0.25 and ext_ring < 0.25 and ext_pinky < 0.25:
            raw_gesture = "closed_fist"
            raw_conf = 0.95

        # 2. Pinch: Thumb tip and Index tip touching/close while at least one other finger is not curled tight
        elif pinch_dist < 0.28:
            raw_gesture = "pinch"
            raw_conf = max(0.6, 1.0 - (pinch_dist / 0.28))

        # 3. Two Finger (Peace/Victory): Index and Middle extended, Ring and Pinky curled
        elif ext_index > 0.45 and ext_middle > 0.45 and ext_ring < 0.35 and ext_pinky < 0.35:
            raw_gesture = "two_finger"
            raw_conf = 0.92

        # 4. Index Pointing: Only Index extended, Middle/Ring/Pinky curled
        elif ext_index > 0.5 and ext_middle < 0.35 and ext_ring < 0.3 and ext_pinky < 0.3:
            raw_gesture = "index_pointing"
            raw_conf = 0.90

        # 5. Hand Rotation: Hand tilted sideways > 45 degrees
        elif norm_rot > 0.28 and (ext_index > 0.3 or ext_middle > 0.3):
            raw_gesture = "hand_rotation"
            raw_conf = min(1.0, 0.6 + norm_rot)

        # 6. Finger Spread / Open Palm
        elif ext_index > 0.4 and ext_middle > 0.4 and ext_ring > 0.4 and ext_pinky > 0.4:
            if spread_val > 0.95:
                raw_gesture = "finger_spread"
                raw_conf = 0.92
            else:
                raw_gesture = "open_palm"
                raw_conf = 0.90
        else:
            raw_gesture = "neutral"
            raw_conf = 0.6

        # Temporal Debounce
        if raw_gesture == self.candidate_gesture:
            self.candidate_count += 1
        else:
            self.candidate_gesture = raw_gesture
            self.candidate_count = 1

        is_new_trigger = False
        if self.candidate_count >= self.debounce_frames and self.current_gesture != self.candidate_gesture:
            last_trig = self.last_trigger_times.get(self.candidate_gesture, 0.0)
            if now - last_trig >= self.cooldown_sec:
                self.current_gesture = self.candidate_gesture
                self.gesture_start_time = now
                self.last_trigger_times[self.candidate_gesture] = now
                is_new_trigger = True

        self.current_confidence = raw_conf
        duration = now - self.gesture_start_time

        return {
            "gesture": self.current_gesture,
            "raw_gesture": raw_gesture,
            "confidence": round(float(self.current_confidence), 2),
            "is_trigger": is_new_trigger,
            "duration": round(duration, 2),
            "features": {
                "pinch_distance": round(float(pinch_dist), 3),
                # A piano-only press hint; leave the shared gesture state machine unchanged.
                "pinch_active": bool(pinch_dist < 0.28),
                "spread": round(float(spread_val), 3),
                "rotation": round(float(norm_rot), 3),
                "index_extended": bool(ext_index > 0.4),
            },
        }

    def _create_result(self, gesture: str, conf: float, is_trig: bool) -> Dict[str, Any]:
        return {
            "gesture": gesture,
            "raw_gesture": gesture,
            "confidence": conf,
            "is_trigger": is_trig,
            "duration": 0.0,
            "features": {},
        }

    def reset(self):
        self.candidate_gesture = "neutral"
        self.candidate_count = 0
        self.current_gesture = "neutral"
        self.current_confidence = 0.0
