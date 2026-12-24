import sys
from types import SimpleNamespace

import numpy as np
import pytest

from backend.app.vision.ip_camera import IPCameraManager, validate_camera_uri


class FakeCapture:
    def __init__(self, uri, opened=True, readable=True):
        self.uri = uri
        self.opened = opened
        self.readable = readable
        self.released = False
    def isOpened(self): return self.opened
    def set(self, *args): return True
    def read(self):
        return (True, np.zeros((20, 30, 3), dtype=np.uint8)) if self.readable else (False, None)
    def release(self): self.released = True
    def getBackendName(self): return "FAKE"


class FakeCV2:
    CAP_PROP_FRAME_WIDTH = 3
    CAP_PROP_FRAME_HEIGHT = 4
    CAP_PROP_FPS = 5
    def __init__(self, opened=True, readable=True):
        self.capture = None
        self.opened = opened
        self.readable = readable
    def VideoCapture(self, uri):
        self.capture = FakeCapture(uri, self.opened, self.readable)
        return self.capture
    def imencode(self, ext, frame):
        return True, np.array([1, 2, 3], dtype=np.uint8)


def _settings(monkeypatch):
    monkeypatch.setattr(
        "backend.app.vision.ip_camera.get_settings",
        lambda: SimpleNamespace(vision_capture_width=640, vision_capture_height=480, vision_target_fps=15),
    )


@pytest.mark.parametrize("uri", [
    "rtsp://camera.local:554/live",
    "rtsps://192.168.1.20:322/stream",
    "http://192.168.1.30:8080/video",
    "https://camera.local/live",
])
def test_valid_camera_uri(uri):
    original, safe = validate_camera_uri(uri)
    assert original == uri
    assert "://" in safe


@pytest.mark.parametrize("uri", ["", "file:///etc/passwd", "ftp://camera/live", "rtsp:///missing-host"])
def test_rejects_unsupported_or_invalid_uri(uri):
    with pytest.raises(ValueError):
        validate_camera_uri(uri)


def test_credentials_are_redacted_from_status(monkeypatch):
    fake = FakeCV2()
    monkeypatch.setitem(sys.modules, "cv2", fake)
    _settings(monkeypatch)
    manager = IPCameraManager()
    status = manager.start("rtsp://alice:secret@192.168.1.20:554/live?token=hidden")
    assert status["state"] == "streaming"
    assert status["uri"] == "rtsp://192.168.1.20:554"
    assert "secret" not in str(status)
    assert "hidden" not in str(status)
    assert status["diagnostics"]["backend"] == "FAKE"


def test_frame_and_stop_release_capture(monkeypatch):
    fake = FakeCV2()
    monkeypatch.setitem(sys.modules, "cv2", fake)
    _settings(monkeypatch)
    manager = IPCameraManager()
    manager.start("rtsp://192.168.1.20/live")
    frame = manager.read_frame()
    assert frame["frame"]["width"] == 30
    assert frame["frame"]["height"] == 20
    assert "data" not in frame["frame"]
    stopped = manager.stop()
    assert stopped["state"] == "disconnected"
    assert fake.capture.released


def test_failed_connection_reports_diagnostic_and_releases(monkeypatch):
    fake = FakeCV2(opened=False)
    monkeypatch.setitem(sys.modules, "cv2", fake)
    _settings(monkeypatch)
    manager = IPCameraManager()
    with pytest.raises(RuntimeError, match="connection failed"):
        manager.start("rtsp://192.168.1.20/live")
    assert fake.capture.released
    assert manager.status()["state"] == "error"
    assert manager.status()["diagnostics"]["connected"] is False


def test_connection_without_frames_releases(monkeypatch):
    fake = FakeCV2(readable=False)
    monkeypatch.setitem(sys.modules, "cv2", fake)
    _settings(monkeypatch)
    manager = IPCameraManager()
    with pytest.raises(RuntimeError, match="did not return"):
        manager.start("rtsp://192.168.1.20/live")
    assert fake.capture.released
