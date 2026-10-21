"""AIRWAVE AI - Vision: Camera & Interaction Zone Calibration

Handles bounding zones, sensitivity multipliers, deadzones,
coordinate mapping, and calibration state persistence.
"""

from typing import Dict, Any, Tuple
import json


class CalibrationManager:
    """Manages spatial calibration boundaries, interaction zones, and coordinate normalization."""

    def __init__(
        self,
        x_min: float = 0.1,
        x_max: float = 0.9,
        y_min: float = 0.15,
        y_max: float = 0.85,
        deadzone_bottom: float = 0.88,
        sensitivity: float = 1.0,
        mirrored: bool = True,
    ):
        self.x_min = x_min
        self.x_max = x_max
        self.y_min = y_min
        self.y_max = y_max
        self.deadzone_bottom = deadzone_bottom
        self.sensitivity = sensitivity
        self.mirrored = mirrored

    def normalize_coordinate(self, raw_x: float, raw_y: float) -> Tuple[float, float, bool]:
        """
        Normalize camera coordinates (0.0-1.0) into calibrated interaction space (0.0-1.0).
        Returns:
            norm_x: Clamped 0.0 - 1.0 mapped horizontal position
            norm_y: Clamped 0.0 - 1.0 mapped vertical position
            is_muted: True if hand is in the deadzone (e.g. pulled down below threshold)
        """
        # Mirrored mode flips horizontal axis for natural user mirror experience
        x = (1.0 - raw_x) if self.mirrored else raw_x
        y = raw_y

        is_muted = y >= self.deadzone_bottom

        # Map to calibrated box
        width = max(0.01, self.x_max - self.x_min)
        height = max(0.01, self.y_max - self.y_min)

        norm_x = (x - self.x_min) / width
        norm_y = (y - self.y_min) / height

        # Apply sensitivity centered around 0.5
        if self.sensitivity != 1.0:
            norm_x = 0.5 + (norm_x - 0.5) * self.sensitivity
            norm_y = 0.5 + (norm_y - 0.5) * self.sensitivity

        norm_x = max(0.0, min(1.0, norm_x))
        norm_y = max(0.0, min(1.0, norm_y))

        return norm_x, norm_y, is_muted

    def is_within_bounds(self, raw_x: float, raw_y: float) -> bool:
        """Check the un-clamped coordinate against the configured interaction area."""
        x = (1.0 - raw_x) if self.mirrored else raw_x
        return self.x_min <= x <= self.x_max and self.y_min <= raw_y <= self.y_max

    def update_bounds(self, x_min: float, x_max: float, y_min: float, y_max: float):
        """Update active interaction box boundaries."""
        if x_max > x_min and y_max > y_min:
            self.x_min = max(0.0, min(0.45, x_min))
            self.x_max = max(0.55, min(1.0, x_max))
            self.y_min = max(0.0, min(0.45, y_min))
            self.y_max = max(0.55, min(1.0, y_max))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x_min": self.x_min,
            "x_max": self.x_max,
            "y_min": self.y_min,
            "y_max": self.y_max,
            "deadzone_bottom": self.deadzone_bottom,
            "sensitivity": self.sensitivity,
            "mirrored": self.mirrored,
        }

    def load_dict(self, data: Dict[str, Any]):
        self.x_min = data.get("x_min", self.x_min)
        self.x_max = data.get("x_max", self.x_max)
        self.y_min = data.get("y_min", self.y_min)
        self.y_max = data.get("y_max", self.y_max)
        self.deadzone_bottom = data.get("deadzone_bottom", self.deadzone_bottom)
        self.sensitivity = data.get("sensitivity", self.sensitivity)
        self.mirrored = data.get("mirrored", self.mirrored)
