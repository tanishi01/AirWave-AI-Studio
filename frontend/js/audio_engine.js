/**
 * AIRWAVE AI - Web Audio API Synthesizer Engine
 * 
 * Provides client-side zero-latency polyphonic synthesis for Air Piano,
 * continuous portamento synthesis for Gesture Theremin, and realtime DSP effects.
 */

class WebAudioEngine {
  constructor() {
    this.ctx = null;
    this.masterGain = null;
    this.filterNode = null;

    // Piano active voices: midi -> { osc, gainNode }
    this.pianoVoices = new Map();
    this.pianoWaveform = "triangle";

    // Theremin nodes
    this.thereminOsc = null;
    this.thereminGain = null;
    this.thereminVibrato = null;
    this.thereminVibratoGain = null;
    this.thereminWaveform = "sine";
    this.isThereminRunning = false;

    this.isInitialized = false;
  }

  init() {
    if (this.isInitialized) return;
    try {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AudioContextClass();

      // Master Gain
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.setValueAtTime(0.75, this.ctx.currentTime);

      // Master Low-Pass Filter
      this.filterNode = this.ctx.createBiquadFilter();
      this.filterNode.type = "lowpass";
      this.filterNode.frequency.setValueAtTime(8000, this.ctx.currentTime);

      this.filterNode.connect(this.masterGain);
      this.masterGain.connect(this.ctx.destination);

      this._initTheremin();
      this.isInitialized = true;
      console.log("[WebAudioEngine] Client-side AudioContext initialized.");
    } catch (e) {
      console.warn("[WebAudioEngine] Web Audio initialization warning:", e);
    }
  }

  resumeContext() {
    if (this.ctx && this.ctx.state === "suspended") {
      this.ctx.resume();
    }
  }

  _initTheremin() {
    this.thereminOsc = this.ctx.createOscillator();
    this.thereminGain = this.ctx.createGain();
    this.thereminOsc.type = this.thereminWaveform;
    this.thereminOsc.frequency.setValueAtTime(440, this.ctx.currentTime);
    this.thereminGain.gain.setValueAtTime(0.0001, this.ctx.currentTime);

    // Vibrato LFO
    this.thereminVibrato = this.ctx.createOscillator();
    this.thereminVibratoGain = this.ctx.createGain();
    this.thereminVibrato.frequency.setValueAtTime(5.5, this.ctx.currentTime);
    this.thereminVibratoGain.gain.setValueAtTime(0.0, this.ctx.currentTime);

    this.thereminVibrato.connect(this.thereminVibratoGain);
    this.thereminVibratoGain.connect(this.thereminOsc.frequency);

    this.thereminOsc.connect(this.thereminGain);
    this.thereminGain.connect(this.filterNode);

    this.thereminOsc.start();
    this.thereminVibrato.start();
    this.isThereminRunning = true;
  }

  // --- Air Piano Voice Management ---

  noteOn(midiNote, velocity = 0.8) {
    if (!this.ctx) this.init();
    this.resumeContext();

    // Release existing voice on same key if present
    if (this.pianoVoices.has(midiNote)) {
      this.noteOff(midiNote);
    }

    const freq = 440 * Math.pow(2, (midiNote - 69) / 12);
    const now = this.ctx.currentTime;

    const osc = this.ctx.createOscillator();
    const gainNode = this.ctx.createGain();

    osc.type = this.pianoWaveform;
    osc.frequency.setValueAtTime(freq, now);

    // ADSR Attack
    gainNode.gain.setValueAtTime(0.0001, now);
    const targetGain = Math.max(0.05, Math.min(1.0, velocity)) * 0.45;
    gainNode.gain.exponentialRampToValueAtTime(targetGain, now + 0.02);
    // Decay to sustain
    gainNode.gain.exponentialRampToValueAtTime(targetGain * 0.7, now + 0.12);

    osc.connect(gainNode);
    gainNode.connect(this.filterNode);

    osc.start(now);
    this.pianoVoices.set(midiNote, { osc, gainNode });
  }

  noteOff(midiNote) {
    if (!this.pianoVoices.has(midiNote) || !this.ctx) return;
    const { osc, gainNode } = this.pianoVoices.get(midiNote);
    const now = this.ctx.currentTime;

    // ADSR Release
    gainNode.gain.cancelScheduledValues(now);
    gainNode.gain.setValueAtTime(gainNode.gain.value, now);
    gainNode.gain.exponentialRampToValueAtTime(0.0001, now + 0.15);

    setTimeout(() => {
      try {
        osc.stop();
        osc.disconnect();
        gainNode.disconnect();
      } catch (e) {}
    }, 180);

    this.pianoVoices.delete(midiNote);
  }

  allNotesOff() {
    for (const midiNote of this.pianoVoices.keys()) {
      this.noteOff(midiNote);
    }
  }

  // --- Gesture Theremin Continuous Pitch & Volume ---

  updateTheremin(freq, amplitude, isMuted = false, vibratoDepth = 0.0) {
    if (!this.ctx) this.init();
    this.resumeContext();
    if (!this.thereminOsc) return;

    const now = this.ctx.currentTime;
    const targetAmp = isMuted ? 0.0001 : Math.max(0.0001, Math.min(0.8, amplitude));
    const targetFreq = Math.max(40, Math.min(3000, freq));

    // Smooth Portamento Glide (prevents clicks)
    this.thereminOsc.frequency.setTargetAtTime(targetFreq, now, 0.04);
    this.thereminGain.gain.setTargetAtTime(targetAmp, now, 0.05);

    // Vibrato
    if (this.thereminVibratoGain) {
      this.thereminVibratoGain.gain.setTargetAtTime(vibratoDepth * targetFreq, now, 0.08);
    }
  }

  setFilterCutoff(hz) {
    if (this.filterNode && this.ctx) {
      this.filterNode.frequency.setTargetAtTime(Math.max(100, Math.min(18000, hz)), this.ctx.currentTime, 0.05);
    }
  }

  setPianoWaveform(waveform) {
    this.pianoWaveform = waveform;
  }

  setThereminWaveform(waveform) {
    this.thereminWaveform = waveform;
    if (this.thereminOsc) {
      this.thereminOsc.type = waveform;
    }
  }

  setMasterVolume(vol) {
    if (this.masterGain && this.ctx) {
      this.masterGain.gain.setTargetAtTime(Math.max(0.0, Math.min(1.0, vol)), this.ctx.currentTime, 0.05);
    }
  }
}

// Global instance
window.audioEngine = new WebAudioEngine();
