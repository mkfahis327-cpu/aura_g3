import threading
import time
from types import SimpleNamespace

import pytest

from backend.app.vision.realtime import RealtimeDetectionManager


class BlockingDetector:
    def __init__(self):
        self.entered = threading.Event()
        self.release = threading.Event()
        self.sequences = []

    def detect_frame(self, frame):
        self.entered.set()
        self.release.wait(timeout=2)
        self.sequences.append(frame)
        return SimpleNamespace(model_dump=lambda mode="json": {"status": "completed", "detections": []})


def test_realtime_queue_is_bounded_and_drops_oldest_pending_frame():
    detector = BlockingDetector()
    manager = RealtimeDetectionManager(max_queue_size=1, detector=detector)
    manager.start()
    manager.submit("frame-1")
    assert detector.entered.wait(timeout=1)
    manager.submit("frame-2")
    accepted = manager.submit("frame-3")
    assert accepted["dropped_frames"] == 1
    assert manager.status()["queue_size"] == 1

    detector.release.set()
    deadline = time.time() + 2
    while manager.status()["processed_frames"] < 2 and time.time() < deadline:
        time.sleep(0.01)
    manager.stop()

    assert detector.sequences == ["frame-1", "frame-3"]
    assert manager.status()["processed_frames"] == 2
    assert manager.status()["dropped_frames"] == 1


def test_realtime_submit_requires_explicit_start():
    manager = RealtimeDetectionManager(max_queue_size=2, detector=BlockingDetector())
    with pytest.raises(RuntimeError, match="not running"):
        manager.submit("frame")


def test_realtime_stop_is_safe_before_start():
    manager = RealtimeDetectionManager(max_queue_size=2, detector=BlockingDetector())
    result = manager.stop()
    assert result["running"] is False
