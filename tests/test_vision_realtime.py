import threading
import time

import pytest

from backend.app.vision.models import BoundingBox, VisionDetection, VisionObservation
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
        return VisionObservation(
            source_id="test",
            task="object_detection",
            model="test-model",
            detections=[
                VisionDetection(
                    label="person",
                    confidence=0.9,
                    bbox=BoundingBox(x1=0.1, y1=0.1, x2=0.5, y2=0.6),
                )
            ],
        )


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
    latest = manager.latest()
    manager.stop()

    assert detector.sequences == ["frame-1", "frame-3"]
    assert manager.status()["processed_frames"] == 2
    assert manager.status()["dropped_frames"] == 1
    assert latest["detections"][0]["track_id"]


def test_realtime_submit_requires_explicit_start():
    manager = RealtimeDetectionManager(max_queue_size=2, detector=BlockingDetector())
    with pytest.raises(RuntimeError, match="not running"):
        manager.submit("frame")


def test_realtime_stop_is_safe_before_start():
    manager = RealtimeDetectionManager(max_queue_size=2, detector=BlockingDetector())
    result = manager.stop()
    assert result["running"] is False


class FailingDetector:
    def detect_frame(self, frame):
        raise RuntimeError("synthetic inference failure")


def test_realtime_reports_latency_and_failed_frames():
    manager = RealtimeDetectionManager(max_queue_size=1, detector=BlockingDetector())
    manager._detector.release.set()
    manager.start()
    manager.submit("frame")
    deadline = time.time() + 2
    while manager.status()["processed_frames"] < 1 and time.time() < deadline:
        time.sleep(0.01)
    status = manager.status()
    latest = manager.latest()
    manager.stop()

    assert status["failed_frames"] == 0
    assert status["last_inference_ms"] is not None
    assert status["average_inference_ms"] is not None
    assert latest["inference_ms"] >= 0


def test_realtime_counts_detector_failures_without_killing_worker():
    manager = RealtimeDetectionManager(max_queue_size=1, detector=FailingDetector())
    manager.start()
    manager.submit("bad-frame")
    deadline = time.time() + 2
    while manager.status()["failed_frames"] < 1 and time.time() < deadline:
        time.sleep(0.01)
    status = manager.status()
    assert status["failed_frames"] == 1
    assert "synthetic inference failure" in status["last_error"]
    # A failed frame must not kill the worker; stop it explicitly afterwards.
    assert status["running"] is True

    manager.stop()
    stopped_status = manager.status()
    assert stopped_status["running"] is False
