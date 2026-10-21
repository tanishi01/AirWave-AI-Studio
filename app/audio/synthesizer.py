"""AIRWAVE AI - Audio: Dual-Engine Synthesizer (Air Piano & Gesture Theremin)

Combines polyphonic Air Piano synthesis and continuous Gesture Theremin synthesis,
interfacing with Pygame mixer for real-time playback and providing buffer outputs.
"""

import numpy as np
import pygame
import threading
import time
from typing import Dict, List, Optional, Tuple, Any

from app.config import settings
from app.audio.oscillators import Oscillator
from app.audio.envelopes import ADSREnvelope
from app.audio.effects import LowPassFilterDSP, DelayEffect, apply_stereo_panning
from app.music.scales import midi_to_freq


class PianoVoice:
    """Individual polyphonic voice instance for Air Piano."""

    def __init__(self, midi_note: int, velocity: float = 0.8, waveform: str = "triangle", sample_rate: int = 44100):
        self.midi_note = midi_note
        self.freq = midi_to_freq(midi_note)
        self.velocity = max(0.1, min(1.0, velocity))
        self.waveform = waveform
        self.sample_rate = sample_rate

        self.osc = Oscillator(sample_rate=sample_rate)
        self.env = ADSREnvelope(sample_rate=sample_rate)
        self.env.trigger_on()

    def note_off(self):
        self.env.trigger_off()

    def is_active(self) -> bool:
        return self.env.is_active()

    def generate_block(self, num_samples: int) -> np.ndarray:
        raw_osc = self.osc.generate_block(self.freq, num_samples, waveform=self.waveform)
        env_curve = self.env.generate_block(num_samples)
        return raw_osc * env_curve * self.velocity


class ThereminEngine:
    """Continuous-pitch and continuous-volume Theremin engine."""

    def __init__(self, sample_rate: int = 44100):
        self.sample_rate = sample_rate
        self.osc = Oscillator(sample_rate=sample_rate)
        self.waveform = "sine"

        self.current_freq = 440.0
        self.target_freq = 440.0
        self.current_amp = 0.0
        self.target_amp = 0.0

        self.vibrato_rate = 5.0
        self.vibrato_depth = 0.0
        self.portamento = 0.15  # Smoothing coefficient (0 = instant, 1 = sluggish)
        self.is_muted = True

    def set_target(self, freq: float, amplitude: float, is_muted: bool = False, vibrato_depth: float = 0.0):
        self.target_freq = max(30.0, min(3500.0, freq))
        self.target_amp = 0.0 if is_muted else max(0.0, min(1.0, amplitude))
        self.is_muted = is_muted
        self.vibrato_depth = max(0.0, min(0.08, vibrato_depth))

    def generate_block(self, num_samples: int) -> np.ndarray:
        if self.is_muted and self.current_amp < 0.001:
            return np.zeros(num_samples, dtype=np.float32)

        # Smooth frequency and amplitude towards targets (prevents clicks)
        self.current_freq += (self.target_freq - self.current_freq) * (1.0 - self.portamento)
        self.current_amp += (self.target_amp - self.current_amp) * 0.25

        samples = self.osc.generate_block(
            frequency=self.current_freq,
            num_samples=num_samples,
            waveform=self.waveform,
            vibrato_rate=self.vibrato_rate,
            vibrato_depth=self.vibrato_depth,
        )
        return samples * self.current_amp


class AudioSynthesizer:
    """Master Synthesizer orchestrating Piano, Theremin, DSP effects, and Pygame mixer audio."""

    def __init__(
        self,
        sample_rate: int = 44100,
        buffer_size: int = 512,
        master_volume: float = 0.8,
    ):
        self.sample_rate = sample_rate
        self.buffer_size = buffer_size
        self.master_volume = master_volume

        # Engines
        self.piano_voices: Dict[int, PianoVoice] = {}
        self.piano_waveform = "triangle"
        self.theremin = ThereminEngine(sample_rate=sample_rate)

        # Effects
        self.lpf = LowPassFilterDSP(sample_rate=sample_rate, cutoff=8000.0)
        self.delay = DelayEffect(sample_rate=sample_rate)
        self.reverb_mix = 0.15
        self.stereo_pan = 0.0

        # Pygame mixer state
        self.is_mixer_initialized = False
        self.is_audio_thread_running = False
        self.audio_thread: Optional[threading.Thread] = None
        self.lock = threading.Lock()

        self._init_pygame_mixer()

    def _init_pygame_mixer(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=self.sample_rate,
                    size=-16,
                    channels=2,
                    buffer=self.buffer_size,
                )
            self.is_mixer_initialized = True
            print("[AudioSynthesizer] Pygame audio mixer initialized.")
        except Exception as e:
            print(f"[AudioSynthesizer] Note: Pygame mixer init: {e}")
            self.is_mixer_initialized = False

    def start_realtime_audio(self):
        """Start background audio synthesis stream."""
        if self.is_audio_thread_running or not self.is_mixer_initialized:
            return
        self.is_audio_thread_running = True
        self.audio_thread = threading.Thread(target=self._audio_stream_loop, daemon=True)
        self.audio_thread.start()

    def _audio_stream_loop(self):
        """Continuously synthesizes and plays blocks via pygame audio channels."""
        channel = pygame.mixer.Channel(0)
        while self.is_audio_thread_running:
            if channel.get_queue() is None or not channel.get_busy():
                with self.lock:
                    stereo_block = self.render_next_block(self.buffer_size)

                # Convert float32 (-1.0 to 1.0) to 16-bit PCM integer
                pcm16 = (stereo_block * 32767.0).astype(np.int16)
                sound = pygame.sndarray.make_sound(pcm16)
                channel.queue(sound)
            else:
                time.sleep(0.004)

    def note_on(self, midi_note: int, velocity: float = 0.8):
        """Trigger Air Piano note."""
        with self.lock:
            # If voice exists, retrigger
            self.piano_voices[midi_note] = PianoVoice(
                midi_note=midi_note,
                velocity=velocity,
                waveform=self.piano_waveform,
                sample_rate=self.sample_rate,
            )

    def note_off(self, midi_note: int):
        """Release Air Piano note."""
        with self.lock:
            if midi_note in self.piano_voices:
                self.piano_voices[midi_note].note_off()

    def all_notes_off(self):
        """Silence all active piano voices."""
        with self.lock:
            for v in self.piano_voices.values():
                v.note_off()

    def update_theremin(self, freq: float, amplitude: float, is_muted: bool = False, vibrato_depth: float = 0.0):
        """Update continuous theremin control targets."""
        with self.lock:
            self.theremin.set_target(freq, amplitude, is_muted, vibrato_depth)

    def render_next_block(self, num_samples: int) -> np.ndarray:
        """
        Synthesize next stereo audio block (shape: (num_samples, 2), float32 range -1.0 to 1.0).
        Thread-safe; can be called for real-time stream or offline WAV generation.
        """
        # 1. Sum piano voices
        piano_mix = np.zeros(num_samples, dtype=np.float32)
        dead_keys = []
        for midi_note, voice in self.piano_voices.items():
            piano_mix += voice.generate_block(num_samples)
            if not voice.is_active():
                dead_keys.append(midi_note)
        for k in dead_keys:
            del self.piano_voices[k]

        # 2. Theremin signal
        theremin_signal = self.theremin.generate_block(num_samples)

        # 3. Sum instruments
        total_mono = piano_mix + theremin_signal

        # 4. Filter & Effects
        filtered = self.lpf.process(total_mono)
        if self.reverb_mix > 0.01:
            processed = self.delay.process(filtered, delay_sec=0.22, feedback=0.3, mix=self.reverb_mix)
        else:
            processed = filtered

        # 5. Panning & Master Volume
        stereo = apply_stereo_panning(processed, pan=self.stereo_pan)
        stereo *= self.master_volume

        # 6. Soft-clip limiter to prevent digital clipping distortion
        stereo = np.tanh(stereo)
        return stereo

    def set_piano_waveform(self, waveform: str):
        if waveform in ["sine", "triangle", "sawtooth", "square"]:
            self.piano_waveform = waveform

    def set_theremin_waveform(self, waveform: str):
        if waveform in ["sine", "triangle", "sawtooth", "square"]:
            self.theremin.waveform = waveform

    def set_filter_cutoff(self, cutoff_hz: float):
        self.lpf.set_cutoff(cutoff_hz)

    def set_master_volume(self, volume: float):
        self.master_volume = max(0.0, min(1.0, float(volume)))

    def stop(self):
        """Terminate audio synthesis thread and cleanup."""
        self.is_audio_thread_running = False
        if self.audio_thread and self.audio_thread.is_alive():
            self.audio_thread.join(timeout=1.0)
        if pygame.mixer.get_init():
            try:
                pygame.mixer.stop()
            except Exception:
                pass
