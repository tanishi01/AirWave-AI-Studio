"""AIRWAVE AI - Vision: MediaPipe Hand Tracking Engine

Detects 1-2 hands, extracts 21 3D landmarks, computes smoothed trajectories,
determines handedness, and renders futuristic neon visual overlays.
"""

from typing import List, Dict, Any, Optional, Tuple
import cv2
import numpy as np
import time

import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

from app.config import settings
from app.vision.landmarks import (
    HAND_CONNECTIONS,
    FINGERTIP_INDICES,
    MCP_INDICES,
    WRIST,
    INDEX_TIP,
    INDEX_PIP,
    MIDDLE_TIP,
    MIDDLE_PIP,
    RING_TIP,
    RING_PIP,
    PINKY_TIP,
    PINKY_PIP,
    THUMB_TIP,
    get_palm_center,
    get_hand_scale,
    is_finger_extended,
    get_finger_spread,
)
from app.vision.smoothing import LandmarkSmoother


class HandTracker:
    """Real-time hand tracking and landmark extraction using MediaPipe Tasks."""

    def __init__(
        self,
        model_path: Optional[str] = None,
        num_hands: int = 2,
        min_detection_confidence: float = 0.6,
        min_tracking_confidence: float = 0.6,
    ):
        self.model_path = model_path or settings.MODEL_PATH
        self.num_hands = num_hands
        self.min_detection_confidence = min_detection_confidence
        self.min_tracking_confidence = min_tracking_confidence

        self.detector: Optional[vision.HandLandmarker] = None
        self.smoothers: Dict[str, LandmarkSmoother] = {
            "Left": LandmarkSmoother(),
            "Right": LandmarkSmoother(),
            "Hand_0": LandmarkSmoother(),
            "Hand_1": LandmarkSmoother(),
        }
        self.is_initialized = False
        self._last_timestamp_ms = -1
        self._init_detector()

    def _init_detector(self):
        try:
            base_options = python.BaseOptions(model_asset_path=self.model_path)
            options = vision.HandLandmarkerOptions(
                base_options=base_options,
                num_hands=self.num_hands,
                min_hand_detection_confidence=self.min_detection_confidence,
                min_hand_presence_confidence=self.min_tracking_confidence,
                min_tracking_confidence=self.min_tracking_confidence,
                running_mode=vision.RunningMode.VIDEO,
            )
            self.detector = vision.HandLandmarker.create_from_options(options)
            self.is_initialized = True
        except Exception as e:
            print(f"[HandTracker] Error initializing HandLandmarker: {e}")
            self.is_initialized = False

    def _next_timestamp_ms(self) -> int:
        """Return a strictly increasing monotonic timestamp for MediaPipe VIDEO mode."""
        timestamp_ms = time.monotonic_ns() // 1_000_000
        self._last_timestamp_ms = max(timestamp_ms, self._last_timestamp_ms + 1)
        return self._last_timestamp_ms

    def process_frame(self, frame_bgr: np.ndarray) -> Dict[str, Any]:
        """
        Process a BGR OpenCV video frame and return hand tracking data.
        Returns:
            dict containing detected hands, smoothed landmarks, fingertip metrics, etc.
        """
        start_time = time.time()
        if not self.is_initialized or self.detector is None or frame_bgr is None:
            return {"hands": [], "latency_ms": 0.0, "success": False}

        h, w, c = frame_bgr.shape
        rgb_frame = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        try:
            detection_result = self.detector.detect_for_video(
                mp_image, self._next_timestamp_ms()
            )
        except Exception as e:
            return {"hands": [], "latency_ms": 0.0, "success": False, "error": str(e)}

        hands_data = []
        raw_landmarks_list = detection_result.hand_landmarks or []
        handedness_list = detection_result.handedness or []

        for idx, landmarks in enumerate(raw_landmarks_list):
            # Handedness label
            hand_label = f"Hand_{idx}"
            confidence = 0.9
            if idx < len(handedness_list) and handedness_list[idx]:
                cat = handedness_list[idx][0]
                hand_label = cat.category_name
                confidence = float(cat.score)

            # Convert to dictionary format
            raw_lms = []
            for lm in landmarks:
                raw_lms.append({
                    "x": float(lm.x),
                    "y": float(lm.y),
                    "z": float(lm.z) if (hasattr(lm, "z") and lm.z is not None) else 0.0,
                    "visibility": float(lm.visibility) if (hasattr(lm, "visibility") and lm.visibility is not None) else 1.0,
                })

            # Smooth landmarks
            smoother = self.smoothers.get(hand_label, self.smoothers["Hand_0"])
            smoothed_lms = smoother.smooth(raw_lms, start_time)

            # Geometric metrics
            palm_x, palm_y = get_palm_center(smoothed_lms)
            scale = get_hand_scale(smoothed_lms)
            spread = get_finger_spread(smoothed_lms)

            # Finger extension states
            extended_flags = {
                "thumb": is_finger_extended(smoothed_lms, THUMB_TIP, THUMB_IP if False else 2),
                "index": is_finger_extended(smoothed_lms, INDEX_TIP, INDEX_PIP),
                "middle": is_finger_extended(smoothed_lms, MIDDLE_TIP, MIDDLE_PIP),
                "ring": is_finger_extended(smoothed_lms, RING_TIP, RING_PIP),
                "pinky": is_finger_extended(smoothed_lms, PINKY_TIP, PINKY_PIP),
            }

            # Primary control point (Index fingertip)
            index_tip = smoothed_lms[INDEX_TIP]
            wrist = smoothed_lms[WRIST]

            hands_data.append({
                "id": idx,
                "label": hand_label,
                "confidence": round(confidence, 3),
                "landmarks": smoothed_lms,
                "raw_landmarks": raw_lms,
                "palm_center": {"x": palm_x, "y": palm_y},
                "wrist": {"x": wrist["x"], "y": wrist["y"]},
                "primary_tip": {"x": index_tip["x"], "y": index_tip["y"]},
                "scale": round(scale, 4),
                "spread": round(spread, 3),
                "fingers_extended": extended_flags,
            })

        latency_ms = (time.time() - start_time) * 1000.0
        return {
            "hands": hands_data,
            "latency_ms": round(latency_ms, 2),
            "success": len(hands_data) > 0,
            "frame_width": w,
            "frame_height": h,
        }

    def render_overlay(self, frame_bgr: np.ndarray, tracking_data: Dict[str, Any]) -> np.ndarray:
        """Draw futuristic cybernetic landmarks and skeleton on OpenCV frame."""
        overlay = frame_bgr.copy()
        h, w, _ = frame_bgr.shape

        for hand in tracking_data.get("hands", []):
            lms = hand["landmarks"]
            # Colors: Electric Cyan (0, 245, 212) BGR -> (212, 245, 0), Violet BGR -> (202, 40, 121)
            is_right = hand["label"] == "Right"
            line_color = (212, 245, 0) if is_right else (202, 40, 121)
            joint_color = (255, 255, 255)
            tip_color = (133, 37, 247)  # Restrained magenta

            # Draw skeleton connections
            for p1_idx, p2_idx in HAND_CONNECTIONS:
                pt1 = (int(lms[p1_idx]["x"] * w), int(lms[p1_idx]["y"] * h))
                pt2 = (int(lms[p2_idx]["x"] * w), int(lms[p2_idx]["y"] * h))
                cv2.line(overlay, pt1, pt2, line_color, 2, cv2.LINE_AA)

            # Draw joints
            for i, lm in enumerate(lms):
                pt = (int(lm["x"] * w), int(lm["y"] * h))
                if i in FINGERTIP_INDICES:
                    cv2.circle(overlay, pt, 6, tip_color, -1, cv2.LINE_AA)
                    cv2.circle(overlay, pt, 8, (255, 255, 255), 1, cv2.LINE_AA)
                else:
                    cv2.circle(overlay, pt, 4, joint_color, -1, cv2.LINE_AA)

            # Draw label
            wrist_pt = (int(lms[WRIST]["x"] * w), int(lms[WRIST]["y"] * h) + 25)
            label_text = f"{hand['label']} ({int(hand['confidence'] * 100)}%)"
            cv2.putText(overlay, label_text, wrist_pt, cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)

        return overlay
