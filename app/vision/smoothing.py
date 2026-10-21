"""AIRWAVE AI - Vision: Landmark Smoothing Filters

Implements the One Euro Filter and Exponential Moving Average filter
to remove high-frequency camera landmark jitter while preserving low-latency response.
Reference: Casiez et al., "1€ Filter: A Simple Speed-based Low-pass Filter for Noisy Input in Interactive Systems" (CHI 2012)
"""

import math
import time
from typing import Dict, List, Optional, Tuple


class LowPassFilter:
    """Standard first-order low-pass filter."""

    def __init__(self, alpha: float = 0.5):
        self.alpha = alpha
        self.y: Optional[float] = None
        self.s: Optional[float] = None

    def filter(self, value: float, alpha: Optional[float] = None) -> float:
        if alpha is not None:
            self.alpha = alpha
        if self.y is None:
            self.s = value
        else:
            self.s = self.alpha * value + (1.0 - self.alpha) * self.s
        self.y = self.s
        return self.y

    def reset(self):
        self.y = None
        self.s = None


class OneEuroFilter:
    """
    Adaptive low-pass filter that adjusts cutoff frequency based on input speed.
    Eliminates jitter at slow speeds and eliminates lag at fast speeds.
    """

    def __init__(
        self,
        freq: float = 30.0,
        min_cutoff: float = 1.0,
        beta: float = 0.007,
        d_cutoff: float = 1.0,
    ):
        self.freq = freq
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff

        self.x_filter = LowPassFilter()
        self.dx_filter = LowPassFilter()
        self.last_time: Optional[float] = None

    def _alpha(self, cutoff: float) -> float:
        te = 1.0 / self.freq
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / te)

    def filter(self, x: float, timestamp: Optional[float] = None) -> float:
        if timestamp is None:
            timestamp = time.time()

        if self.last_time is not None and timestamp > self.last_time:
            self.freq = 1.0 / (timestamp - self.last_time)
        self.last_time = timestamp

        # Estimate derivative (speed)
        prev_x = self.x_filter.y
        dx = 0.0 if prev_x is None else (x - prev_x) * self.freq
        edx = self.dx_filter.filter(dx, self._alpha(self.d_cutoff))

        # Dynamic cutoff frequency
        cutoff = self.min_cutoff + self.beta * abs(edx)
        return self.x_filter.filter(x, self._alpha(cutoff))

    def reset(self):
        self.x_filter.reset()
        self.dx_filter.reset()
        self.last_time = None


class LandmarkSmoother:
    """Smooths a full set of 21 (x, y, z) hand landmarks across time."""

    def __init__(self, num_landmarks: int = 21, min_cutoff: float = 1.2, beta: float = 0.01):
        self.num_landmarks = num_landmarks
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.filters: Dict[str, OneEuroFilter] = {}
        self._init_filters()

    def _init_filters(self):
        self.filters = {}
        for i in range(self.num_landmarks):
            self.filters[f"{i}_x"] = OneEuroFilter(min_cutoff=self.min_cutoff, beta=self.beta)
            self.filters[f"{i}_y"] = OneEuroFilter(min_cutoff=self.min_cutoff, beta=self.beta)
            self.filters[f"{i}_z"] = OneEuroFilter(min_cutoff=self.min_cutoff, beta=self.beta)

    def smooth(self, landmarks: List[Dict[str, float]], timestamp: Optional[float] = None) -> List[Dict[str, float]]:
        """Apply One Euro Filter to each landmark coordinate."""
        smoothed = []
        for i, lm in enumerate(landmarks):
            sx = self.filters[f"{i}_x"].filter(lm["x"], timestamp)
            sy = self.filters[f"{i}_y"].filter(lm["y"], timestamp)
            sz = self.filters[f"{i}_z"].filter(lm.get("z", 0.0), timestamp)
            smoothed.append({
                "x": sx,
                "y": sy,
                "z": sz,
                "visibility": lm.get("visibility", 1.0),
            })
        return smoothed

    def reset(self):
        for f in self.filters.values():
            f.reset()
