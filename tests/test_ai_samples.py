import json
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

import pytest

from app.ai.gemini_client import GeminiAPIError, GeminiMusicClient
from app.api.routes import generate_ai_sample, validate_ai_sample_sequence
from app.config import settings


def test_piano_and_theremin_requests_share_the_same_provider_configuration():
    result = {"candidates": [{"content": {"parts": [{"text": json.dumps({"notes": []})}]}}]}
    responses = [BytesIO(json.dumps(result).encode()), BytesIO(json.dumps(result).encode())]
    with patch("app.ai.gemini_client.urlopen", side_effect=responses) as provider_request:
        client = GeminiMusicClient("test-key")
        client.generate_sample_sequence("piano")
        client.generate_sample_sequence("theremin")

    piano_request, theremin_request = [call.args[0] for call in provider_request.call_args_list]
    assert piano_request.full_url == theremin_request.full_url
    assert piano_request.headers == theremin_request.headers
    piano_body = json.loads(piano_request.data)
    theremin_body = json.loads(theremin_request.data)
    assert piano_body["generationConfig"] == theremin_body["generationConfig"]
    assert "for piano" in piano_body["contents"][0]["parts"][0]["text"]
    assert "for theremin" in theremin_body["contents"][0]["parts"][0]["text"]
    assert "48 through 72" in piano_body["contents"][0]["parts"][0]["text"]
    assert "48 through 84" in theremin_body["contents"][0]["parts"][0]["text"]


def test_valid_ai_sequence_is_normalized_for_piano_and_theremin():
    payload = {"notes": [{"midi": 60, "duration": 0.25}, {"midi": 61, "duration": 0.5}, {"midi": 72, "duration": 0.3}]}

    piano = validate_ai_sample_sequence(payload, "piano")
    theremin = validate_ai_sample_sequence(payload, "theremin")

    assert piano[0] == {"name": "C4", "midi": 60, "duration": 0.25}
    assert theremin == piano


@pytest.mark.parametrize("payload", [
    {"notes": []},
    {"notes": [{"midi": 60, "duration": 0.2}] * 9},
    {"notes": [{"midi": 47, "duration": 0.2}] * 3},
    {"notes": [{"midi": 60, "duration": 0.9}] * 3},
    {"notes": [{"midi": 60, "duration": 0.8}] * 6},
])
def test_invalid_ai_sequences_are_rejected(payload):
    with pytest.raises(ValueError):
        validate_ai_sample_sequence(payload, "piano")


def test_theremin_range_allows_upper_notes_outside_piano_range():
    payload = {"notes": [{"midi": 84, "duration": 0.2}] * 3}
    assert validate_ai_sample_sequence(payload, "theremin")[0]["midi"] == 84
    with pytest.raises(ValueError):
        validate_ai_sample_sequence(payload, "piano")


def test_gemini_sample_generation_parses_provider_json():
    result = {"notes": [{"midi": 60, "duration": 0.25}] * 4}
    provider_response = {"candidates": [{"content": {"parts": [{"text": json.dumps(result)}]}}]}
    client = GeminiMusicClient("test-key")

    with patch("app.ai.gemini_client.urlopen", return_value=BytesIO(json.dumps(provider_response).encode())) as request:
        assert client.generate_sample_sequence("piano") == result
    assert request.call_args.args[0].full_url.endswith("gemini-3.1-flash-lite:generateContent")
    assert request.call_args.args[0].get_header("X-goog-api-key") == "test-key"
    request_body = json.loads(request.call_args.args[0].data)
    assert request_body["generationConfig"] == {"responseMimeType": "application/json"}


def test_openai_client_parses_json_melody_with_server_side_key():
    from app.ai.openai_client import API_URL, MODEL, OpenAIMusicClient

    melody = {"notes": [{"midi": 60, "duration": 0.25}] * 4}
    response = {"choices": [{"message": {"content": json.dumps(melody)}}]}
    with patch("app.ai.openai_client.urlopen", return_value=BytesIO(json.dumps(response).encode())) as request:
        result = OpenAIMusicClient("test-openai-key").generate_sample_sequence("piano")

    outgoing = request.call_args.args[0]
    body = json.loads(outgoing.data)
    assert result == melody
    assert outgoing.full_url == API_URL
    assert outgoing.get_header("Authorization") == "Bearer test-openai-key"
    assert body["model"] == MODEL
    assert body["response_format"] == {"type": "json_object"}
    assert '"notes"' in body["messages"][0]["content"]


@pytest.mark.parametrize(("http_status", "provider_body", "expected_category", "expected_status"), [
    (401, {}, "authentication", 502),
    (403, {}, "authentication", 502),
    (400, {"error": {"status": "INVALID_ARGUMENT"}}, "invalid_request", 502),
    (400, {"error": {"status": "INVALID_ARGUMENT", "details": [{"reason": "API_KEY_INVALID"}]}}, "authentication", 502),
    (404, {"error": {"status": "NOT_FOUND"}}, "invalid_request", 502),
    (429, {"error": {"status": "RESOURCE_EXHAUSTED"}}, "quota_or_rate_limit", 429),
    (429, {"error": {"status": "RESOURCE_EXHAUSTED", "details": [{"reason": "RATE_LIMIT_EXCEEDED"}]}}, "rate_limit", 429),
    (429, {"error": {"status": "RESOURCE_EXHAUSTED", "details": [{"reason": "QUOTA_EXCEEDED"}]}}, "quota_exhausted", 429),
    (429, {"error": {"status": "RESOURCE_EXHAUSTED", "message": "You exceeded your current quota. Check billing."}}, "quota_exhausted", 429),
    (400, {"error": {"status": "FAILED_PRECONDITION"}}, "provider_error", 502),
    (402, {}, "provider_error", 502),
    (503, {"error": {"status": "UNAVAILABLE", "message": "secret request details"}}, "temporary_failure", 502),
])
def test_gemini_provider_errors_are_classified_safely(http_status, provider_body, expected_category, expected_status, caplog):
    error = HTTPError(
        "https://example.invalid",
        http_status,
        "provider error",
        {},
        BytesIO(json.dumps(provider_body).encode()),
    )
    with patch("app.ai.gemini_client.urlopen", side_effect=error):
        with pytest.raises(GeminiAPIError) as raised:
            GeminiMusicClient("test-key").generate_sample_sequence("theremin")
    assert raised.value.category == expected_category
    assert raised.value.status_code == expected_status
    assert "secret request details" not in str(raised.value)
    assert "test-key" not in str(raised.value)
    assert "secret request details" not in caplog.text
    assert "test-key" not in caplog.text
    assert "authorization" not in caplog.text.lower()


def test_gemini_requires_a_configured_key_without_exposing_it():
    with pytest.raises(GeminiAPIError, match="GEMINI_API_KEY") as raised:
        GeminiMusicClient().generate_sample_sequence("piano")
    assert raised.value.status_code == 503


def test_sample_endpoint_returns_validated_gemini_notes(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
    generated = {"notes": [{"midi": 60 + i, "duration": 0.25} for i in range(4)]}
    with patch("app.ai.gemini_client.GeminiMusicClient.generate_sample_sequence", return_value=generated):
        response = generate_ai_sample("piano")
    assert response["instrument"] == "piano"
    assert response["notes"][0] == {"name": "C4", "midi": 60, "duration": 0.25}


def test_sample_endpoint_exposes_rate_limit_as_retryable_http_status(monkeypatch):
    from fastapi import HTTPException

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
    with patch(
        "app.ai.gemini_client.GeminiMusicClient.generate_sample_sequence",
        side_effect=GeminiAPIError(429, "Gemini free-tier limit reached. Please wait and try again."),
    ):
        with pytest.raises(HTTPException) as raised:
            generate_ai_sample("theremin")
    assert raised.value.status_code == 429


def test_sample_endpoint_uses_gemini(monkeypatch):
    generated = {"notes": [{"midi": 60 + i, "duration": 0.25} for i in range(4)]}
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
    with patch("app.ai.gemini_client.GeminiMusicClient.generate_sample_sequence", return_value=generated) as gemini:
        result = generate_ai_sample("piano")
    gemini.assert_called_once_with("piano")
    assert result["notes"][0] == {"name": "C4", "midi": 60, "duration": 0.25}


def _configure_ai_sample_providers(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "gemini-test-key")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "openai-test-key")
    monkeypatch.setattr(settings, "AI_SAMPLES_PROVIDER", "gemini")
    monkeypatch.setattr(settings, "AI_SAMPLES_FALLBACK_PROVIDER", "openai")


def test_sample_endpoint_keeps_successful_gemini_as_primary(monkeypatch):
    _configure_ai_sample_providers(monkeypatch)
    generated = {"notes": [{"midi": 60 + i, "duration": 0.25} for i in range(4)]}
    with patch("app.ai.gemini_client.GeminiMusicClient.generate_sample_sequence", return_value=generated) as gemini:
        with patch("app.ai.openai_client.OpenAIMusicClient.generate_sample_sequence") as openai:
            result = generate_ai_sample("piano")
    gemini.assert_called_once_with("piano")
    openai.assert_not_called()
    assert result["notes"][0]["name"] == "C4"


def test_sample_endpoint_falls_back_to_openai_on_gemini_quota(monkeypatch):
    _configure_ai_sample_providers(monkeypatch)
    generated = {"notes": [{"midi": 60 + i, "duration": 0.25} for i in range(4)]}
    with patch(
        "app.ai.gemini_client.GeminiMusicClient.generate_sample_sequence",
        side_effect=GeminiAPIError(429, "Gemini quota appears exhausted.", "quota_exhausted"),
    ) as gemini, patch(
        "app.ai.openai_client.OpenAIMusicClient.generate_sample_sequence", return_value=generated,
    ) as openai:
        result = generate_ai_sample("theremin")
    gemini.assert_called_once_with("theremin")
    openai.assert_called_once_with("theremin")
    assert result["instrument"] == "theremin"
    assert result["notes"][0]["midi"] == 60


def test_sample_endpoint_returns_clear_error_when_openai_fallback_fails(monkeypatch):
    from fastapi import HTTPException

    from app.ai.openai_client import OpenAIAPIError

    _configure_ai_sample_providers(monkeypatch)
    with patch(
        "app.ai.gemini_client.GeminiMusicClient.generate_sample_sequence",
        side_effect=GeminiAPIError(429, "Gemini quota appears exhausted.", "quota_exhausted"),
    ), patch(
        "app.ai.openai_client.OpenAIMusicClient.generate_sample_sequence",
        side_effect=OpenAIAPIError(502, "OpenAI is temporarily unavailable.", "temporary_failure"),
    ) as openai:
        with pytest.raises(HTTPException) as raised:
            generate_ai_sample("piano")
    openai.assert_called_once_with("piano")
    assert raised.value.status_code == 502
    assert "Gemini failed" in raised.value.detail
    assert "OpenAI fallback failed" in raised.value.detail


def test_invalid_gemini_output_fails_validation_without_openai_fallback(monkeypatch):
    from fastapi import HTTPException

    _configure_ai_sample_providers(monkeypatch)
    invalid = {"notes": [{"midi": 47, "duration": 0.2}] * 3}
    with patch(
        "app.ai.gemini_client.GeminiMusicClient.generate_sample_sequence", return_value=invalid,
    ), patch("app.ai.openai_client.OpenAIMusicClient.generate_sample_sequence") as openai:
        with pytest.raises(HTTPException) as raised:
            generate_ai_sample("piano")
    openai.assert_not_called()
    assert raised.value.status_code == 502
    assert raised.value.detail == "The AI provider returned an invalid note sequence."
