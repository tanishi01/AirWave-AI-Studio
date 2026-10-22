"""Backend-only Gemini client for AI sample melodies."""

import json
import logging
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


MODEL = "gemini-3.1-flash-lite"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
logger = logging.getLogger(__name__)


class GeminiAPIError(Exception):
    """Provider failure with a safe HTTP status and user-facing message."""

    def __init__(self, status_code: int, message: str, category: str = "provider_error"):
        super().__init__(message)
        self.status_code = status_code
        self.category = category


class GeminiMusicClient:
    """Generate structured short melodies without exposing the API key."""

    def __init__(self, api_key: str = ""):
        self.api_key = api_key.strip()

    def is_available(self) -> bool:
        return bool(self.api_key)

    def generate_sample_sequence(self, instrument: str) -> Optional[Dict[str, Any]]:
        if not self.is_available():
            raise GeminiAPIError(503, "AI sample generation needs GEMINI_API_KEY configured in .env.")
        if instrument not in {"piano", "theremin"}:
            raise ValueError("Unknown sample instrument")

        midi_range = "48 through 72" if instrument == "piano" else "48 through 84"
        prompt = (
            f"Compose an original short melody for {instrument}. Return only a JSON object in this shape: "
            '{"notes":[{"midi":60,"duration":0.35}]}. Include 4 to 6 notes, '
            f"with integer MIDI values from {midi_range}. Each duration is seconds from 0.15 to 0.8; "
            "total duration must be under 4 seconds."
        )
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }).encode("utf-8")
        request = Request(
            API_URL,
            data=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
            method="POST",
        )

        try:
            with urlopen(request, timeout=20) as response:
                provider_data = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            provider_status, provider_reasons, provider_message = self._error_metadata(error)
            if error.code in {401, 403} or provider_status in {"UNAUTHENTICATED", "PERMISSION_DENIED"} or "API_KEY_INVALID" in provider_reasons:
                category = "authentication"
                safe_message = "Gemini authentication failed. Check that GEMINI_API_KEY is valid and API access is enabled."
            elif error.code == 429 or provider_status in {"RESOURCE_EXHAUSTED", "QUOTA_EXCEEDED"}:
                if provider_status == "QUOTA_EXCEEDED" or provider_reasons & {"QUOTA_EXCEEDED", "BILLING_DISABLED"} or any(
                    clue in provider_message for clue in ("quota", "billing", "free tier")
                ):
                    category = "quota_exhausted"
                    safe_message = "Gemini quota appears exhausted. Check the project's quota and billing in Google AI Studio."
                elif provider_reasons & {"RATE_LIMIT_EXCEEDED", "RATE_LIMIT"} or any(
                    clue in provider_message for clue in ("rate limit", "per minute", "per day", "too many requests")
                ):
                    category = "rate_limit"
                    safe_message = "Gemini request rate limit reached. Wait before trying again."
                else:
                    category = "quota_or_rate_limit"
                    safe_message = "Gemini returned a resource limit error. Check rate limits and quota in Google AI Studio."
            elif error.code == 402 or provider_status == "FAILED_PRECONDITION":
                category = "provider_error"
                safe_message = "Gemini project prerequisites are not met. Check the API project and account eligibility."
            elif error.code in {400, 404} or provider_status in {"INVALID_ARGUMENT", "NOT_FOUND"}:
                category = "invalid_request"
                safe_message = "Gemini rejected the sample request. Check the model and request configuration."
            else:
                category = "provider_error"
                if error.code >= 500 or error.code == 408:
                    category = "temporary_failure"
                    safe_message = "Gemini is temporarily unavailable. Please try again later."
                else:
                    category = "provider_error"
                    safe_message = "Gemini could not generate this sample. Check the model and request configuration."

            logger.warning("Gemini sample request failed (http_status=%d category=%s)", error.code, category)
            raise GeminiAPIError(429 if error.code == 429 else 502, safe_message, category) from None
        except (URLError, TimeoutError, OSError):
            raise GeminiAPIError(502, "Gemini is temporarily unavailable. Please try again later.", "temporary_failure") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GeminiAPIError(502, "Gemini returned an invalid response. Please try again.", "invalid_response") from None

        try:
            text = provider_data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError):
            raise GeminiAPIError(502, "Gemini returned an invalid melody. Please try again.", "invalid_response") from None

    @staticmethod
    def _error_metadata(error: HTTPError):
        """Read provider clues for classification without returning or logging raw details."""
        try:
            payload = json.loads(error.read().decode("utf-8"))
            provider_error = payload.get("error", {})
            details = provider_error.get("details", [])
            reasons = {
                item.get("reason")
                for item in details
                if isinstance(item, dict) and isinstance(item.get("reason"), str)
            }
            status = provider_error.get("status", "")
            message = provider_error.get("message", "")
            return (
                status if isinstance(status, str) else "",
                reasons,
                message.lower() if isinstance(message, str) else "",
            )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, AttributeError, TypeError):
            return "", set(), ""
