"""AIRWAVE AI - Unit Tests: Gesture Recognition & ML Classifier
"""

import pytest
import numpy as np
from app.gestures.features import extract_gesture_features
from app.gestures.recognizer import GestureRecognizer, resolve_piano_gesture
from app.gestures.classifier import GestureMLClassifier, GESTURE_CLASSES
from app.gestures.mappings import GestureMappingEngine
from app.vision.calibration import CalibrationManager


def _create_mock_landmarks(fist=False, pinch=False, open_palm=False, pointing=False):
    """Helper to synthesize mock 21 landmarks for testing."""
    landmarks = []
    # Wrist at (0.5, 0.8)
    landmarks.append({"x": 0.5, "y": 0.8, "z": 0.0})

    if fist:
        for i in range(1, 21):
            landmarks.append({"x": 0.5, "y": 0.75, "z": 0.0})
    elif pointing:
        for i in range(1, 21):
            if i in [5, 6, 7, 8]:
                landmarks.append({"x": 0.45, "y": 0.6 - (i - 5) * 0.12, "z": 0.0})
            else:
                landmarks.append({"x": 0.5, "y": 0.75, "z": 0.0})
    else:
        # Anatomically extended open palm
        # Thumb: 1, 2, 3, 4
        landmarks.extend([
            {"x": 0.44, "y": 0.72, "z": 0.0},
            {"x": 0.38, "y": 0.65, "z": 0.0},
            {"x": 0.34, "y": 0.58, "z": 0.0},
            {"x": 0.30, "y": 0.50, "z": 0.0},
        ])
        # Index: 5, 6, 7, 8
        landmarks.extend([
            {"x": 0.42, "y": 0.55, "z": 0.0},
            {"x": 0.42, "y": 0.42, "z": 0.0},
            {"x": 0.42, "y": 0.30, "z": 0.0},
            {"x": 0.42, "y": 0.18, "z": 0.0},
        ])
        # Middle: 9, 10, 11, 12
        landmarks.extend([
            {"x": 0.50, "y": 0.52, "z": 0.0},
            {"x": 0.50, "y": 0.38, "z": 0.0},
            {"x": 0.50, "y": 0.25, "z": 0.0},
            {"x": 0.50, "y": 0.14, "z": 0.0},
        ])
        # Ring: 13, 14, 15, 16
        landmarks.extend([
            {"x": 0.58, "y": 0.55, "z": 0.0},
            {"x": 0.58, "y": 0.42, "z": 0.0},
            {"x": 0.58, "y": 0.30, "z": 0.0},
            {"x": 0.58, "y": 0.18, "z": 0.0},
        ])
        # Pinky: 17, 18, 19, 20
        landmarks.extend([
            {"x": 0.65, "y": 0.60, "z": 0.0},
            {"x": 0.66, "y": 0.48, "z": 0.0},
            {"x": 0.67, "y": 0.38, "z": 0.0},
            {"x": 0.68, "y": 0.26, "z": 0.0},
        ])

    if pinch:
        landmarks[4] = dict(landmarks[8])
    return landmarks


def test_feature_extraction():
    lms = _create_mock_landmarks(open_palm=True)
    feats = extract_gesture_features(lms)
    assert len(feats) == 16
    assert isinstance(feats, np.ndarray)


def test_gesture_recognition_fist_and_open():
    recognizer = GestureRecognizer(debounce_frames=1, cooldown_sec=0.0)

    # Test Fist
    fist_lms = _create_mock_landmarks(fist=True)
    res_fist = recognizer.recognize(fist_lms)
    assert res_fist["gesture"] == "closed_fist"

    # Test Open Palm / Spread
    open_lms = _create_mock_landmarks(open_palm=True)
    res_open = recognizer.recognize(open_lms)
    assert res_open["gesture"] in ["open_palm", "finger_spread"]


def test_valid_pinch_signal_is_not_lost_to_fist_gesture_priority():
    recognizer = GestureRecognizer(debounce_frames=1, cooldown_sec=0.4)

    valid_pinch = recognizer.recognize(_create_mock_landmarks(pinch=True))
    curled_pinch = recognizer.recognize(_create_mock_landmarks(fist=True, pinch=True))
    closed_fist_landmarks = _create_mock_landmarks(fist=True)
    closed_fist_landmarks[4] = {"x": 0.35, "y": 0.75, "z": 0.0}
    closed_fist = recognizer.recognize(closed_fist_landmarks)

    assert valid_pinch["features"]["pinch_active"] is True
    assert curled_pinch["features"]["pinch_active"] is True
    assert closed_fist["features"]["pinch_active"] is False
    assert resolve_piano_gesture("closed_fist", valid_pinch["features"]) == "pinch"
    assert resolve_piano_gesture("closed_fist", curled_pinch["features"]) == "pinch"
    assert resolve_piano_gesture("closed_fist", closed_fist["features"]) == "closed_fist"


def test_gesture_debounce():
    # Debounce requires 3 consecutive identical frames
    recognizer = GestureRecognizer(debounce_frames=3, cooldown_sec=0.0)
    fist_lms = _create_mock_landmarks(fist=True)

    # 1st frame
    r1 = recognizer.recognize(fist_lms)
    assert r1["gesture"] == "neutral"

    # 2nd frame
    r2 = recognizer.recognize(fist_lms)
    assert r2["gesture"] == "neutral"

    # 3rd frame: reaches threshold
    r3 = recognizer.recognize(fist_lms)
    assert r3["gesture"] == "closed_fist"


def test_ml_classifier_training_and_evaluation():
    classifier = GestureMLClassifier(k=3)
    assert classifier.is_trained is True

    # Run evaluation
    eval_metrics = classifier.evaluate()
    assert eval_metrics["accuracy"] > 70.0
    assert "confusion_matrix" in eval_metrics
    assert eval_metrics["total_samples"] > 0

    # Prediction
    lms = _create_mock_landmarks(fist=True)
    pred_label, conf = classifier.predict(lms)
    assert pred_label in GESTURE_CLASSES
    assert 0.0 <= conf <= 1.0


def test_mirrored_calibration_bounds_use_unclamped_coordinates():
    calibration = CalibrationManager(
        x_min=0.1, x_max=0.9, y_min=0.15, y_max=0.85, mirrored=True
    )
    frame_x = 0.25
    calibration_x = 1.0 - frame_x
    norm_x, _, _ = calibration.normalize_coordinate(calibration_x, 0.5)

    assert norm_x == pytest.approx((frame_x - 0.1) / 0.8)
    assert calibration.is_within_bounds(calibration_x, 0.5)
    assert not calibration.is_within_bounds(1.0 - 0.05, 0.5)
    assert not calibration.is_within_bounds(1.0 - 0.5, 0.9)


def test_air_piano_play_note_mapping_is_index_pointing_only():
    mappings = GestureMappingEngine()

    assert mappings.get_action("index_pointing", "piano") == "play_note"
    assert mappings.get_action("neutral", "piano") is None
    assert mappings.get_action("open_palm", "piano") == "sustain_toggle"
