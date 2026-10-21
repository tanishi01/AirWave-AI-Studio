"""AIRWAVE AI - Audio: Effects & Spatial Processing

Provides real-time DSP effects:
- Low-Pass Filter (One-pole Butterworth)
- Stereo Panner (Constant-power sine/cosine panning)
- Ping-pong / Feedback Delay & Reverb space simulation
"""

import numpy as np
import math
from typing import Tuple


class LowPassFilterDSP:
    """Real-time 1-pole low-pass filter for dynamic cutoff modulation."""

    def __init__(self, sample_rate: int = 44100, cutoff: float = 8000.0):
        self.sample_rate = sample_rate
        self.y_prev = 0.0
        self.set_cutoff(cutoff)

    def set_cutoff(self, cutoff: float):
        cutoff = max(40.0, min(float(cutoff), self.sample_rate * 0.45))
        # Standard 1-pole low-pass filter coefficient
        self.alpha = 1.0 - math.exp(-2.0 * math.pi * cutoff / self.sample_rate)

    def process(self, x: np.ndarray) -> np.ndarray:
        y = np.zeros_like(x)
        current = self.y_prev
        a = self.alpha
        for i in range(len(x)):
            current = a * x[i] + (1.0 - a) * current
            y[i] = current
        self.y_prev = current
        return y


class DelayEffect:
    """Feedback delay line for spatial ambiance."""

    def __init__(self, sample_rate: int = 44100, max_delay_sec: float = 1.0):
        self.sample_rate = sample_rate
        self.buffer_size = int(sample_rate * max_delay_sec)
        self.buffer = np.zeros(self.buffer_size, dtype=np.float32)
        self.write_pos = 0

    def process(self, x: np.ndarray, delay_sec: float = 0.25, feedback: float = 0.35, mix: float = 0.25) -> np.ndarray:
        delay_samples = int(max(1, min(self.buffer_size - 1, delay_sec * self.sample_rate)))
        output = np.zeros_like(x)

        for i in range(len(x)):
            read_pos = (self.write_pos - delay_samples + self.buffer_size) % self.buffer_size
            delayed = self.buffer[read_pos]
            self.buffer[self.write_pos] = x[i] + delayed * feedback
            output[i] = x[i] * (1.0 - mix) + delayed * mix
            self.write_pos = (self.write_pos + 1) % self.buffer_size

        return output


def apply_stereo_panning(mono_samples: np.ndarray, pan: float = 0.0) -> np.ndarray:
    """
    Constant power stereo panning.
    pan: -1.0 (Full Left) to +1.0 (Full Right), 0.0 is Center.
    Returns: shape (num_samples, 2) stereo float32 array.
    """
    clamped_pan = max(-1.0, min(1.0, pan))
    angle = (clamped_pan + 1.0) * (np.pi / 4.0)  # 0 to pi/2
    left_gain = float(np.cos(angle))
    right_gain = float(np.sin(angle))

    left = mono_samples * left_gain
    right = mono_samples * right_gain
    return np.column_stack((left, right)).astype(np.float32)
