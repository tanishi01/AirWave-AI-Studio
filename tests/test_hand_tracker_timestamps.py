from types import SimpleNamespace

import numpy as np

from app.vision.hand_tracker import HandTracker


def test_process_frame_uses_video_mode_with_increasing_monotonic_timestamps(monkeypatch):
    tracker = object.__new__(HandTracker)
    tracker._last_timestamp_ms = -1
    tracker.is_initialized = True

    class FakeDetector:
        def __init__(self):
            self.timestamps = []

        def detect_for_video(self, _image, timestamp_ms):
            self.timestamps.append(timestamp_ms)
            return SimpleNamespace(hand_landmarks=[], handedness=[])

    detector = FakeDetector()
    tracker.detector = detector
    monotonic_times = iter((100_000_000, 100_000_000, 99_000_000))
    monkeypatch.setattr(
        "app.vision.hand_tracker.time.monotonic_ns",
        lambda: next(monotonic_times),
    )

    frame = np.zeros((2, 2, 3), dtype=np.uint8)
    for _ in range(3):
        tracker.process_frame(frame)

    assert detector.timestamps == [100, 101, 102]
