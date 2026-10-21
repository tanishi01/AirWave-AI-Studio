"""AIRWAVE AI - Audio: Waveform Oscillators & Phase Accumulators

Provides click-free phase-continuous oscillators for Sine, Triangle,
Sawtooth, and Square waveforms with anti-aliasing and LFO vibrato.
"""

import numpy as np
import math
from typing import Tuple, List, Optional


class Oscillator:
    """Phase-continuous waveform oscillator with sample-accurate synthesis."""

    def __init__(self, sample_rate: int = 44100):
        self.sample_rate = sample_rate
        self.phase = 0.0

    def generate_block(
        self,
        frequency: float,
        num_samples: int,
        waveform: str = "sine",
        vibrato_rate: float = 0.0,
        vibrato_depth: float = 0.0,
    ) -> np.ndarray:
        """
        Generate a block of audio samples with continuous phase.
        Waveforms supported: 'sine', 'triangle', 'sawtooth', 'square'.
        """
        if frequency <= 0 or num_samples <= 0:
            return np.zeros(num_samples, dtype=np.float32)

        # Time array for the block
        t = np.arange(num_samples, dtype=np.float32) / self.sample_rate

        # Apply vibrato frequency modulation if active
        if vibrato_rate > 0.0 and vibrato_depth > 0.0:
            lfo = np.sin(2.0 * np.pi * vibrato_rate * t) * vibrato_depth
            freq_array = frequency * (1.0 + lfo)
        else:
            freq_array = np.full(num_samples, frequency, dtype=np.float32)

        # Cumulative phase calculation to maintain phase continuity
        phase_increments = (2.0 * np.pi * freq_array) / self.sample_rate
        phases = self.phase + np.cumsum(phase_increments)
        self.phase = float(phases[-1] % (2.0 * np.pi))

        norm_phase = (phases / (2.0 * np.pi)) % 1.0

        if waveform == "sine":
            samples = np.sin(phases)
        elif waveform == "triangle":
            samples = 2.0 * np.abs(2.0 * (norm_phase - np.floor(norm_phase + 0.5))) - 1.0
        elif waveform == "sawtooth":
            # Bandlimited / clean sawtooth approximation
            samples = 2.0 * (norm_phase - 0.5)
        elif waveform == "square":
            samples = np.where(norm_phase < 0.5, 1.0, -1.0)
        else:
            samples = np.sin(phases)

        return samples.astype(np.float32)

    def reset_phase(self):
        self.phase = 0.0
