from types import SimpleNamespace

import numpy as np
import pytest

from backend.app.vision import service


class FakeCapture:
    def __init__(self, path):
        self.frames = [np.zeros((24, 32, 3), dtype=np.uint8) for _ in range(5)]
        self.index = 0
        self.released = False

    def isOpened(self):
        return True

    def get(self, prop):
        return {1: 5.0, 2: 5}.get(prop, 0)

    def read(self):
        if self.index >= len(self.frames):
            return False, None
        frame = self.frames[self.index]
        self.index += 1
        return True, frame

    def release(self):
        self.released = True


class FakeCV2:
    IMREAD_COLOR = 1
    CAP_PROP_FPS = 1
    CAP_PROP_FRAME_COUNT = 2

    def __init__(self):
        self.capture = None

    def VideoCapture(self, path):
        self.capture = FakeCapture(path)
        return self.capture

    def imencode(self, extension, image):
        return True, np.array([1, 2, 3], dtype=np.uint8)


def test_normalize_image_returns_non_serialized_frame(monkeypatch):
    fake = FakeCV2()
    fake.imdecode = lambda data, mode: np.zeros((12, 20, 3), dtype=np.uint8)
    monkeypatch.setattr(service, "_opencv", lambda: fake)

    result = service.normalize_image(b"image-bytes")

    assert result["width"] == 20
    assert result["height"] == 12
    assert result["encoding"] == "bgr"
    assert result["frame"].data
    assert "data" not in result["frame"].model_dump()


def test_normalize_image_rejects_corrupt_image(monkeypatch):
    fake = FakeCV2()
    fake.imdecode = lambda data, mode: None
    monkeypatch.setattr(service, "_opencv", lambda: fake)

    with pytest.raises(ValueError, match="not a readable image"):
        service.normalize_image(b"not-an-image")


def test_video_ingestion_samples_frames_and_releases_capture(monkeypatch):
    fake = FakeCV2()
    monkeypatch.setattr(service, "_opencv", lambda: fake)

    result = service.ingest_video("sample.mp4", frame_interval_ms=400, max_frames=10)

    assert result["frame_count"] == 5
    assert result["duration_ms"] == 1000
    assert result["frames"][0]["width"] == 32
    assert result["frames"][0]["timestamp_ms"] == 0
    assert fake.capture.released is True


def test_video_ingestion_enforces_frame_limit(monkeypatch):
    fake = FakeCV2()
    monkeypatch.setattr(service, "_opencv", lambda: fake)

    result = service.ingest_video("sample.mp4", frame_interval_ms=100, max_frames=2)

    assert result["frame_count"] == 2
    assert result["truncated"] is True
    assert fake.capture.released is True


def test_video_ingestion_rejects_invalid_sampling_limits():
    with pytest.raises(ValueError, match="at least 1"):
        service.ingest_video("sample.mp4", frame_interval_ms=0)
    with pytest.raises(ValueError, match="between 1 and 300"):
        service.ingest_video("sample.mp4", max_frames=301)


def test_frame_summary_never_exposes_pixel_bytes(monkeypatch):
    fake = FakeCV2()
    fake.imdecode = lambda data, mode: np.zeros((12, 20, 3), dtype=np.uint8)
    monkeypatch.setattr(service, "_opencv", lambda: fake)

    summary = service.frame_summary(service.normalize_image(b"image-bytes"))

    assert summary["frame"]["width"] == 20
    assert "data" not in summary["frame"]
