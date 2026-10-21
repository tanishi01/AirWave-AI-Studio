"""AIRWAVE AI - AI: Unified Music Copilot (Claude API + Local Music Engine)

Provides intelligent music theory pairing, automatic preset generation,
melody ideas, practice guidance, and natural-language sound design.
Seamlessly falls back to an offline rule-based music assistant when Claude is unavailable.
"""

from typing import Dict, Any, Optional, List
import re

from app.ai.claude_client import ClaudeMusicClient
from app.ai.schemas import CopilotResponseSchema, InstrumentConfigSchema, MelodyNoteSchema
from app.music.scales import NOTE_NAMES, SCALE_INTERVALS, get_scale_notes
from app.music.chords import get_diatonic_chords, generate_progression
from app.music.melody import generate_melody_motif, PRACTICE_EXERCISES


class MusicCopilot:
    """Intelligent copilot orchestrating Claude AI and deterministic local music theory."""

    def __init__(self, api_key: Optional[str] = None):
        self.claude_client = ClaudeMusicClient(api_key=api_key)

    def process_query(self, prompt: str, current_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Process user natural-language prompt.
        Attempts Claude API first; if unavailable, uses offline deterministic music engine.
        """
        context = current_context or {}
        prompt_lower = prompt.lower().strip()

        # 1. Try real Claude API if configured
        if self.claude_client.is_available():
            claude_result = self.claude_client.query_copilot(prompt, context)
            if claude_result:
                return claude_result

        # 2. Local Music Intelligence Engine (Offline Rule-Based Fallback)
        return self._local_music_engine(prompt_lower, context)

    def _local_music_engine(self, text: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Deterministic, rule-based music theory intelligence.
        Accurately interprets musical intent, generates chords, melodies, and studio parameters.
        """
        # Detect Root Key from prompt
        root = "C"
        for n in ["C#", "F#", "G#", "D#", "A#", "Db", "Eb", "Gb", "Ab", "Bb", "C", "D", "E", "F", "G", "A", "B"]:
            pattern = rf"\b{re.escape(n.lower())}\b"
            if re.search(pattern, text):
                root = n.capitalize()
                break

        # Detect Scale
        scale = "major"
        if "minor pentatonic" in text:
            scale = "pentatonic_minor"
        elif "pentatonic" in text:
            scale = "pentatonic_major"
        elif "harmonic minor" in text:
            scale = "harmonic_minor"
        elif "dorian" in text:
            scale = "dorian"
        elif "blues" in text:
            scale = "blues"
        elif "minor" in text or "dark" in text or "sad" in text:
            scale = "minor"

        # Detect mood / style intent
        if any(w in text for w in ["ambient", "relaxing", "calm", "meditation", "space", "chill"]):
            title = "Ambient Meditation Preset"
            explanation = (
                f"Selected {root} Pentatonic with a soft sine waveform, deep low-pass filtration (3200 Hz), "
                "and an expansive 45% reverb mix. Pentatonic notes contain no harsh dissonant intervals (tritones or minor seconds), "
                "allowing your hand to glide freely across the interaction zone creating effortless ambient serenity."
            )
            config = {
                "instrument_mode": "theremin" if "theremin" in text else "piano",
                "root": root,
                "scale": "pentatonic_major" if scale == "major" else "pentatonic_minor",
                "waveform": "sine",
                "filter_cutoff": 3200.0,
                "reverb_mix": 0.45,
                "tempo_bpm": 80,
            }
            chords = [f"{root}maj7", "Am7", "Fmaj7", "Gadd9"]
            contour = "wave"
            tips = ["Move your hand slowly; MotionScore rewards gentle motion with longer reverb decays.", "Open your palm flat to sustain harmonic drone resonance."]

        elif any(w in text for w in ["dark", "mysterious", "spooky", "noir", "shadow"]):
            title = "Dark & Mysterious Sound Profile"
            explanation = (
                f"Configured {root} Harmonic Minor with a rich sawtooth waveform and a darker 2400 Hz cutoff filter. "
                "Harmonic minor introduces a dramatic augmented second interval (between the 6th and 7th degrees), "
                "creating intense cinematic mystery and tension."
            )
            config = {
                "instrument_mode": "theremin" if "theremin" in text else "piano",
                "root": root,
                "scale": "harmonic_minor",
                "waveform": "sawtooth",
                "filter_cutoff": 2400.0,
                "reverb_mix": 0.35,
                "tempo_bpm": 105,
            }
            chords = [f"{root}m", f"{root}m(maj7)", "Ab", "Bdim"]
            contour = "descending"
            tips = ["Lower your hand vertically to enter darker bass registers.", "Tilt your hand sideways to manipulate filter resonance."]

        elif any(w in text for w in ["synthwave", "cyberpunk", "retro", "80s", "neon"]):
            title = "Neon Synthwave Cyber Preset"
            explanation = (
                f"Dialed in {root} Minor using punchy sawtooth oscillators, bright 11,000 Hz filter cutoff, "
                "and classic 80s chorus ambiance. Perfect for driving, arpeggiated basslines and expressive leads."
            )
            config = {
                "instrument_mode": "piano",
                "root": root,
                "scale": "minor",
                "waveform": "sawtooth",
                "filter_cutoff": 11000.0,
                "reverb_mix": 0.25,
                "tempo_bpm": 128,
            }
            chords = [f"{root}m", "Eb", "Bb", "Ab"]
            contour = "ascending"
            tips = ["Move rapidly horizontally across the keys to trigger rapid synth arpeggios.", "Use two-finger peace gesture to jump up an octave instantly."]

        elif any(w in text for w in ["practice", "exercise", "beginner", "learn"]):
            title = f"Beginner Practice Routine ({root} {scale.replace('_', ' ').title()})"
            explanation = (
                f"Structured practice routine in {root} {scale.replace('_', ' ').title()}. "
                "Begin with a steady ascending run, focusing on keeping your wrist level and your index fingertip steady above the virtual keys."
            )
            config = {
                "instrument_mode": "piano",
                "root": root,
                "scale": scale,
                "waveform": "triangle",
                "filter_cutoff": 8000.0,
                "reverb_mix": 0.15,
                "tempo_bpm": 100,
            }
            diatonics = get_diatonic_chords(root, scale)
            chords = [d["symbol"] for d in diatonics[:4]]
            contour = "ascending"
            tips = ["Keep your hand approximately 1.5 to 2.5 feet from the camera.", "Watch the on-screen active key highlight to verify trigger precision."]

        else:
            title = f"Musical Setup: {root} {scale.replace('_', ' ').title()}"
            explanation = (
                f"Configured instrument in {root} {scale.replace('_', ' ').title()}. "
                "This standard diatonic palette gives you complete melodic flexibility with clean harmonic cohesion."
            )
            config = {
                "instrument_mode": context.get("instrument_mode", "piano"),
                "root": root,
                "scale": scale,
                "waveform": "triangle",
                "filter_cutoff": 8500.0,
                "reverb_mix": 0.2,
                "tempo_bpm": 120,
            }
            diatonics = get_diatonic_chords(root, scale)
            chords = [d["symbol"] for d in diatonics[:4]]
            contour = "wave"
            tips = ["Index finger pointing mode controls individual notes with highest precision.", "Curl fingers into a closed fist to instantly silence all active sound."]

        # Generate accompanying melody motif
        melody_data = generate_melody_motif(root=root, scale_type=scale, length=6, contour=contour)
        motif_notes = [
            {"note": n["name"], "midi": n["midi"], "duration": n["duration"]}
            for n in melody_data.get("notes", [])
        ]

        return {
            "assistant_type": "local_music_engine",
            "title": title,
            "explanation": explanation,
            "suggested_config": config,
            "recommended_chords": chords,
            "melody_motif": motif_notes,
            "practice_tips": tips,
        }
