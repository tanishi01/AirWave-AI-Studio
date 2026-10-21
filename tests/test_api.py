"""AIRWAVE AI - Unit & Integration Tests: REST API & Copilot Endpoints
"""

import pytest
from starlette.testclient import TestClient
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_status_endpoint(client):
    res = client.get("/api/status")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "online"
    assert "camera" in data
    assert "telemetry" in data


def test_scales_endpoint(client):
    res = client.get("/api/scales?root=C&scale_type=major")
    assert res.status_code == 200
    data = res.json()
    assert "available_scales" in data
    assert len(data["keyboard_layout"]) == 25


def test_progressions_endpoint(client):
    res = client.get("/api/progressions?root=C&scale_type=major")
    assert res.status_code == 200
    data = res.json()
    assert len(data["diatonic_chords"]) == 7
    assert len(data["progression_presets"]) > 0


def test_copilot_local_fallback(client):
    res = client.post("/api/copilot", json={
        "prompt": "Create a relaxing ambient sound",
        "current_context": {"instrument_mode": "piano"},
    })
    assert res.status_code == 200
    data = res.json()
    assert "assistant_type" in data
    assert "suggested_config" in data
    assert "title" in data
    assert len(data["recommended_chords"]) > 0


def test_exercises_and_scoring_api(client):
    res = client.get("/api/exercises")
    assert res.status_code == 200
    assert len(res.json()["exercises"]) > 0

    score_res = client.post("/api/exercises/score", json={
        "expected_midis": [60, 62, 64],
        "played_midis": [60, 62, 64],
    })
    assert score_res.status_code == 200
    assert score_res.json()["accuracy"] == 100.0


def test_calibration_api(client):
    # GET
    res = client.get("/api/calibration")
    assert res.status_code == 200

    # POST
    update_res = client.post("/api/calibration", json={
        "x_min": 0.12,
        "x_max": 0.88,
        "y_min": 0.18,
        "y_max": 0.82,
        "deadzone_bottom": 0.9,
        "sensitivity": 1.2,
        "mirrored": True,
    })
    assert update_res.status_code == 200
    assert update_res.json()["calibration"]["x_min"] == 0.12


def test_motionscore_presets_endpoint(client):
    res = client.get("/api/presets")
    assert res.status_code == 200
    data = res.json()
    assert "ambient_flow" in data["presets"]
    assert "classical_air_piano" in data["presets"]
    assert "synthwave_motion" in data["presets"]


def test_visionlab_evaluate_endpoint(client):
    res = client.post("/api/visionlab/evaluate")
    assert res.status_code == 200
    data = res.json()
    assert data["is_evaluated"] is True
    assert data["overall_accuracy_percent"] > 0
    assert "confusion_matrix" in data


def test_camera_reopen_endpoint(client):
    res = client.post("/api/camera/reopen")
    assert res.status_code == 200
    data = res.json()
    assert "camera_status" in data
    assert "is_running" in data["camera_status"]

