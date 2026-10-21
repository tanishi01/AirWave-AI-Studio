"""AIRWAVE AI - Unit Tests: Audio Synthesis & DSP Events
"""

import pytest
import numpy as np
from app.audio.oscillators import Oscillator
from app.audio.envelopes import ADSREnvelope
from app.audio.effects import LowPassFilterDSP, apply_stereo_panning
from app.audio.synthesizer import AudioSynthesizer


def test_oscillator_waveforms():
    osc = Oscillator(sample_rate=44100)
    for wave in ["sine", "triangle", "sawtooth", "square"]:
        block = osc.generate_block(frequency=440.0, num_samples=512, waveform=wave)
        assert len(block) == 512
        assert block.dtype == np.float32
        # Amplitude within [-1.05, 1.05]
        assert np.max(np.abs(block)) <= 1.05


def test_adsr_envelope():
    env = ADSREnvelope(sample_rate=44100, attack_sec=0.01, decay_sec=0.01, sustain_level=0.5, release_sec=0.02)
    assert not env.is_active()

    env.trigger_on()
    assert env.is_active()

    # Generate attack/decay block
    block1 = env.generate_block(num_samples=441)
    assert np.max(block1) > 0.1

    # Trigger release
    env.trigger_off()
    block_rel = env.generate_block(num_samples=2000)
    assert block_rel[-1] <= 0.01


def test_dsp_low_pass_filter():
    lpf = LowPassFilterDSP(sample_rate=44100, cutoff=1000.0)
    # High frequency test tone (10 kHz)
    t = np.linspace(0, 0.01, 441, False)
    high_tone = np.sin(2 * np.pi * 10000 * t).astype(np.float32)
    filtered = lpf.process(high_tone)

    # Filtered amplitude should be significantly attenuated
    assert np.max(np.abs(filtered)) < np.max(np.abs(high_tone)) * 0.5


def test_stereo_panning():
    mono = np.ones(100, dtype=np.float32)
    stereo_center = apply_stereo_panning(mono, pan=0.0)
    assert stereo_center.shape == (100, 2)
    # Center pan has equal left and right energy
    assert stereo_center[0, 0] == pytest.approx(stereo_center[0, 1], 0.01)

    stereo_left = apply_stereo_panning(mono, pan=-1.0)
    # Left channel has energy, right channel is near zero
    assert stereo_left[0, 0] > 0.9
    assert stereo_left[0, 1] < 0.01


def test_audio_synthesizer_polyphony_and_theremin():
    synth = AudioSynthesizer(sample_rate=44100, master_volume=0.8)

    # Trigger piano note
    synth.note_on(midi_note=60, velocity=0.9)
    assert 60 in synth.piano_voices

    # Render block
    block = synth.render_next_block(num_samples=512)
    assert block.shape == (512, 2)
    assert np.max(np.abs(block)) > 0.01

    # Release piano note
    synth.note_off(midi_note=60)

    # Update theremin
    synth.update_theremin(freq=520.0, amplitude=0.7, is_muted=False)
    block_theremin = synth.render_next_block(num_samples=512)
    assert np.max(np.abs(block_theremin)) > 0.01
