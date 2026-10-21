"""AIRWAVE AI - Audio: ADSR Envelope Generator

Produces smooth amplitude envelopes (Attack, Decay, Sustain, Release)
to eliminate clicks and provide expressive articulation.
"""

import numpy as np
from typing import Optional


class ADSREnvelope:
    """Sample-accurate ADSR envelope state machine."""

    STATE_OFF = 0
    STATE_ATTACK = 1
    STATE_DECAY = 2
    STATE_SUSTAIN = 3
    STATE_RELEASE = 4

    def __init__(
        self,
        sample_rate: int = 44100,
        attack_sec: float = 0.015,
        decay_sec: float = 0.08,
        sustain_level: float = 0.7,
        release_sec: float = 0.15,
    ):
        self.sample_rate = sample_rate
        self.attack_sec = max(0.001, attack_sec)
        self.decay_sec = max(0.001, decay_sec)
        self.sustain_level = max(0.0, min(1.0, sustain_level))
        self.release_sec = max(0.005, release_sec)

        self.state = self.STATE_OFF
        self.current_level = 0.0

    def trigger_on(self):
        """Note-on event."""
        self.state = self.STATE_ATTACK

    def trigger_off(self):
        """Note-off event."""
        self.state = self.STATE_RELEASE

    def is_active(self) -> bool:
        return self.state != self.STATE_OFF or self.current_level > 0.001

    def generate_block(self, num_samples: int) -> np.ndarray:
        """Generate an envelope multiplier array for the next sample block."""
        if num_samples <= 0 or self.state == self.STATE_OFF:
            return np.zeros(num_samples, dtype=np.float32)

        curve = np.zeros(num_samples, dtype=np.float32)
        attack_rate = 1.0 / (self.attack_sec * self.sample_rate)
        decay_rate = (1.0 - self.sustain_level) / (self.decay_sec * self.sample_rate)
        release_rate = self.current_level / (self.release_sec * self.sample_rate)

        for i in range(num_samples):
            if self.state == self.STATE_ATTACK:
                self.current_level += attack_rate
                if self.current_level >= 1.0:
                    self.current_level = 1.0
                    self.state = self.STATE_DECAY
            elif self.state == self.STATE_DECAY:
                self.current_level -= decay_rate
                if self.current_level <= self.sustain_level:
                    self.current_level = self.sustain_level
                    self.state = self.STATE_SUSTAIN
            elif self.state == self.STATE_SUSTAIN:
                self.current_level = self.sustain_level
            elif self.state == self.STATE_RELEASE:
                self.current_level -= release_rate
                if self.current_level <= 0.0001:
                    self.current_level = 0.0
                    self.state = self.STATE_OFF

            curve[i] = self.current_level

        return curve
