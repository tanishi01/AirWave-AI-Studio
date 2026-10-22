from pathlib import Path

from app.diagnostics.evaluation import VisionLabEvaluator
from app.gestures.classifier import GestureMLClassifier
from app.gestures.mappings import DEFAULT_PIANO_MAPPINGS, DEFAULT_THEREMIN_MAPPINGS
from app.storage.repositories import GestureSampleRepository


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_settings_lists_read_only_default_gesture_mappings_and_status():
    html = (PROJECT_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    app_js = (PROJECT_ROOT / "frontend" / "js" / "app.js").read_text(encoding="utf-8")

    assert "informational only; these are not editable here" in html
    for gesture, piano_action in DEFAULT_PIANO_MAPPINGS.items():
        theremin_action = DEFAULT_THEREMIN_MAPPINGS[gesture]
        assert f"<tr><td>{gesture}</td><td>{piano_action}</td><td>{theremin_action}</td></tr>" in html
    assert 'id="settings-camera-status"' in html
    assert 'fetch("/api/status")' in app_js
    for element_id in (
        "btn-save-calib", "slider-calib-xmin", "slider-calib-xmax",
        "slider-calib-ymin", "slider-calib-ymax", "slider-calib-sens",
    ):
        assert f'id="{element_id}"' in html


def test_visionlab_reports_sample_sources_and_does_not_duplicate_saved_samples(monkeypatch):
    landmarks = [
        {"x": (index % 5) * 0.08, "y": (index // 5) * 0.08, "z": 0.0}
        for index in range(21)
    ]
    rows = [
        {"id": 101, "gesture_label": "open_palm", "landmarks": landmarks},
        {"id": 102, "gesture_label": "closed_fist", "landmarks": landmarks},
    ]
    monkeypatch.setattr(GestureSampleRepository, "get_all", staticmethod(lambda: rows))

    classifier = GestureMLClassifier()
    evaluator = VisionLabEvaluator(classifier)
    expected_prototypes = len(classifier.features)

    first = evaluator.run_benchmark()
    second = evaluator.run_benchmark()

    assert first["generated_prototype_samples"] == expected_prototypes
    assert first["saved_gesture_samples"] == 2
    assert first["total_benchmark_samples"] == expected_prototypes + 2
    assert second["total_benchmark_samples"] == first["total_benchmark_samples"]
    assert len(classifier.features) == expected_prototypes + 2
    assert first["evaluation_method"] == "leave_one_out_cross_validation"
    assert first["accuracy_scope"] == "sample_vectors_not_live_camera_accuracy"
    assert "landmark_stability_index" not in first

