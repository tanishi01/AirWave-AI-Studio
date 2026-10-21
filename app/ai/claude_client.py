"""AIRWAVE AI - AI: Secure Claude API Client

Provides backend-only Anthropic Claude API communication.
Never exposes API keys to client-side code, frontend bundles, or error logs.
"""

from typing import Optional, Dict, Any
import os
import json
import anthropic

from app.config import settings
from app.ai.schemas import CopilotResponseSchema


class ClaudeMusicClient:
    """Secure Claude API client with structured JSON parsing."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        self.client: Optional[anthropic.Anthropic] = None
        if self.api_key and len(self.api_key.strip()) > 5:
            try:
                self.client = anthropic.Anthropic(api_key=self.api_key.strip())
            except Exception as e:
                print(f"[ClaudeMusicClient] Warning: Failed to initialize Anthropic client: {e}")
                self.client = None

    def is_available(self) -> bool:
        return self.client is not None

    def query_copilot(self, prompt: str, current_context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Query Claude API for music composition advice and settings."""
        if not self.is_available():
            return None

        system_instruction = (
            "You are AIRWAVE AI Copilot, a master music theorist, synthesist, and AI pairing assistant "
            "for a camera-controlled Air Piano & Gesture Theremin. "
            "The user interacts using hand gestures. Respond strictly with a valid JSON object matching this schema:\n"
            "{\n"
            '  "assistant_type": "claude_ai",\n'
            '  "title": "Short title",\n'
            '  "explanation": "Music theory rationale and sound design tips",\n'
            '  "suggested_config": {\n'
            '     "instrument_mode": "piano" or "theremin",\n'
            '     "root": "C",\n'
            '     "scale": "major" or "minor" or "pentatonic_major" or "pentatonic_minor" or "blues" or "dorian",\n'
            '     "waveform": "sine" or "triangle" or "sawtooth" or "square",\n'
            '     "filter_cutoff": 6000,\n'
            '     "reverb_mix": 0.3,\n'
            '     "tempo_bpm": 120\n'
            "  },\n"
            '  "recommended_chords": ["Cmaj7", "Am7", "Dm7", "G7"],\n'
            '  "melody_motif": [{"note": "C4", "midi": 60, "duration": 0.5}],\n'
            '  "practice_tips": ["Keep your wrist elevated", "Use open palm to sustain"]\n'
            "}"
        )

        user_content = f"User Request: {prompt}\nCurrent Studio Context: {json.dumps(current_context)}"

        try:
            message = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=1024,
                system=system_instruction,
                messages=[{"role": "user", "content": user_content}],
            )
            response_text = message.content[0].text.strip()
            # Extract JSON block if surrounded by markdown fences
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()

            data = json.loads(response_text)
            data["assistant_type"] = "claude_ai"
            return data
        except Exception as e:
            print(f"[ClaudeMusicClient] API Request failed: {e}")
            return None
