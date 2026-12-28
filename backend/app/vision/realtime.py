"""Bounded asynchronous inference queue with latency and failure telemetry."""
from __future__ import annotations

import queue
import threading
import time
from collections import deque
from typing import Any


class RealtimeDetectionManager:
    """Single-worker inference pipeline with bounded memory and drop-oldest backpressure."""

    def __init__(self, max_queue_size: int = 2, detector: Any = None):
        if max_queue_size < 1:
            raise ValueError("max_queue_size must be at least 1.")
        self.max_queue_size = max_queue_size
        self._detector = detector
        self._queue: queue.Queue = queue.Queue(maxsize=max_queue_size)
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._running = False
        self._submitted = 0
        self._processed = 0
        self._failed = 0
        self._dropped = 0
        self._last_error: str | None = None
        self._latest: dict | None = None
        self._results: deque[dict] = deque(maxlen=20)
        self._latencies_ms: deque[float] = deque(maxlen=100)
        self._last_inference_ms: float | None = None
        from backend.app.vision.tracking import ObjectTracker
        self._tracker = ObjectTracker()

    def start(self) -> dict:
        with self._lock:
            if self._running:
                return self.status()
            self._stop_event.clear()
            self._tracker.reset()
            self._latest = None
            self._running = True
            self._worker = threading.Thread(target=self._run, name="aura-vision-inference", daemon=True)
            self._worker.start()
            return self.status()

    def submit(self, frame) -> dict:
        with self._lock:
            if not self._running:
                raise RuntimeError("Real-time detection is not running. Start the pipeline first.")
            self._submitted += 1
            sequence = self._submitted
            item = (sequence, frame)
            try:
                self._queue.put_nowait(item)
            except queue.Full:
                try:
                    self._queue.get_nowait()
                    self._queue.task_done()
                    self._dropped += 1
                except queue.Empty:
                    pass
                self._queue.put_nowait(item)
            return {"accepted": True, "sequence": sequence, "queue_size": self._queue.qsize(),
                    "dropped_frames": self._dropped}

    def _run(self):
        while not self._stop_event.is_set() or not self._queue.empty():
            try:
                sequence, frame = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue
            started = time.perf_counter()
            try:
                detector = self._detector
                if detector is None:
                    from backend.app.vision.object_detection import object_detector
                    detector = object_detector
                observation = detector.detect_frame(frame)
                tracked_detections = self._tracker.update(observation.detections)
                observation = observation.model_copy(update={"detections": tracked_detections})
                payload = observation.model_dump(mode="json")
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                payload["sequence"] = sequence
                payload["inference_ms"] = elapsed_ms
                with self._lock:
                    self._latest = payload
                    self._results.append(payload)
                    self._processed += 1
                    self._last_inference_ms = elapsed_ms
                    self._latencies_ms.append(elapsed_ms)
                    self._last_error = None
            except Exception as exc:
                with self._lock:
                    self._failed += 1
                    self._last_error = f"{type(exc).__name__}: {exc}"
            finally:
                self._queue.task_done()

        with self._lock:
            self._running = False

    def latest(self) -> dict | None:
        with self._lock:
            return self._latest

    def status(self) -> dict:
        with self._lock:
            average = sum(self._latencies_ms) / len(self._latencies_ms) if self._latencies_ms else None
            return {
                "running": self._running,
                "queue_size": self._queue.qsize(),
                "max_queue_size": self.max_queue_size,
                "submitted_frames": self._submitted,
                "processed_frames": self._processed,
                "failed_frames": self._failed,
                "dropped_frames": self._dropped,
                "last_inference_ms": self._last_inference_ms,
                "average_inference_ms": round(average, 2) if average is not None else None,
                "latency_sample_count": len(self._latencies_ms),
                "last_error": self._last_error,
                "tracking": self._tracker.status(),
            }

    def stop(self, timeout: float = 5.0) -> dict:
        with self._lock:
            worker = self._worker
            self._stop_event.set()
        if worker and worker.is_alive():
            worker.join(timeout=max(0.1, timeout))
        with self._lock:
            if worker and worker.is_alive():
                self._last_error = "Worker did not stop within the timeout."
            else:
                self._running = False
                self._worker = None
                self._tracker.reset()
        return self.status()


def create_realtime_manager(max_queue_size: int | None = None) -> RealtimeDetectionManager:
    if max_queue_size is None:
        from backend.app.core.config import get_settings
        max_queue_size = get_settings().vision_max_queue_size
    return RealtimeDetectionManager(max_queue_size=max_queue_size)


realtime_detection_manager = create_realtime_manager()
