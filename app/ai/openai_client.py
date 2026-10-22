"""Backend-only OpenAI client for AI sample melodies."""

import json
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


API_URL = "https://api.openai.com/v1/chat/completions"
MODEL = "gpt-4o-mini"


class OpenAIAPIError(Exception):
    """Provider failure with a safe HTTP status and user-facing message."""

    def __init__(self, status_code: int, message: str, category: str = "provider_error"):
        super().__init__(message)
        self.status_code = status_code
        self.category = category


class OpenAIMusicClient:
    """Generate a JSON melody without exposing the API key."""

    def __init__(self, api_key: str = ""):
        self.api_key = api_key.strip()

    def generate_sample_sequence(self, instrument: str) -> Optional[Dict[str, Any]]:
        if not self.api_key:
            raise OpenAIAPIError(503, "OpenAI fallback needs OPENAI_API_KEY configured in .env.", "configuration")
        if instrument not in {"piano", "theremin"}:
            raise ValueError("Unknown sample instrument")

        midi_range = "48 through 72" if instrument == "piano" else "48 through 84"
        prompt = (
            f"Compose an original short melody for {instrument}. Return only a JSON object in this shape: "
            '{"notes":[{"midi":60,"duration":0.35}]}. Include 4 to 6 notes, '
            f"with integer MIDI values from {midi_range}. Each duration is seconds from 0.15 to 0.8; "
            "total duration must be under 4 seconds."
        )
        request_body = json.dumps({
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "response_format": {"type": "json_object"},
        }).encode("utf-8")
        request = Request(
            API_URL,
            data=request_body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=20) as response:
                provider_data = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            if error.code == 429:
                raise OpenAIAPIError(429, "OpenAI rate limit or quota reached. Please try again later.", "rate_limit") from None
            if error.code in {401, 403}:
                raise OpenAIAPIError(502, "OpenAI authentication failed. Check OPENAI_API_KEY.", "authentication") from None
            if error.code >= 500 or error.code == 408:
                raise OpenAIAPIError(502, "OpenAI is temporarily unavailable. Please try again later.", "temporary_failure") from None
            if error.code in {400, 404}:
                raise OpenAIAPIError(502, "OpenAI rejected the sample request. Check the model and request configuration.", "invalid_request") from None
            raise OpenAIAPIError(502, "OpenAI could not generate this sample.", "provider_error") from None
        except (URLError, TimeoutError, OSError):
            raise OpenAIAPIError(502, "OpenAI is temporarily unavailable. Please try again later.", "temporary_failure") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise OpenAIAPIError(502, "OpenAI returned an invalid response.", "invalid_response") from None

        try:
            content = provider_data["choices"][0]["message"]["content"]
            return json.loads(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError):
            raise OpenAIAPIError(502, "OpenAI returned an invalid melody.", "invalid_response") from None
