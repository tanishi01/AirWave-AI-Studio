"""AIRWAVE AI - AI: Pydantic Data Schemas for Music Copilot

Defines structured response contracts for AI suggestions,
scale recommendations, melody ideas, and instrument configurations.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class InstrumentConfigSchema(BaseModel):
    instrument_mode: str = Field(default="piano", description="'piano' or 'theremin'")
    root: str = Field(default="C", description="Root pitch e.g. 'C', 'A', 'F#'")
    scale: str = Field(default="major", description="Scale type e.g. 'major', 'minor', 'pentatonic_major'")
    waveform: str = Field(default="triangle", description="'sine', 'triangle', 'sawtooth', 'square'")
    filter_cutoff: float = Field(default=8000.0, description="Low-pass filter cutoff in Hz")
    reverb_mix: float = Field(default=0.2, description="Reverb wet/dry mix between 0.0 and 1.0")
    tempo_bpm: int = Field(default=120, description="Tempo in BPM")


class MelodyNoteSchema(BaseModel):
    note: str
    midi: int
    duration: float


class CopilotResponseSchema(BaseModel):
    assistant_type: str = Field(description="'claude_ai' or 'local_music_engine'")
    title: str = Field(description="Short title of recommendation")
    explanation: str = Field(description="Detailed music theory explanation")
    suggested_config: Optional[InstrumentConfigSchema] = None
    recommended_chords: Optional[List[str]] = None
    melody_motif: Optional[List[MelodyNoteSchema]] = None
    practice_tips: Optional[List[str]] = None
