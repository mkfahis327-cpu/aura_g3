import sys
from types import SimpleNamespace

import numpy as np
import pytest

from backend.app.vision.usb_camera import USBCameraManager


class FakeCapture:
    def __init__(self, index):
        self.index = index
        self.released = False
    def isOpened(self): return True
    def set(self, *args): return True
    def read(self): return True, np.zeros((24, 32, 3), dtype=np.uint8)
    def release(self): self.released = True


class FakeCV2:
    CAP_PROP_FRAME_WIDTH = 3
    CAP_PROP_FRAME_HEIGHT = 4
    CAP_PROP_FPS = 5
    def __init__(self):
        self.capture = None
    def VideoCapture(self, index):
        self.capture = FakeCapture(index)
        return self.capture
    def imencode(self, ext, frame):
        return True, np.array([1, 2, 3], dtype=np.uint8)


def test_status_does_not_open_camera():
    manager = USBCameraManager()
    assert manager.status()["state"] == "disconnected"
    assert manager._capture is None


def test_start_capture_frame_and_stop(monkeypatch):
    fake = FakeCV2()
    monkeypatch.setitem(sys.modules, "cv2", fake)
    monkeypatch.setattr(
        "backend.app.vision.usb_camera.get_settings",
        lambda: SimpleNamespace(vision_capture_width=640, vision_capture_height=480, vision_target_fps=15),
    )
    manager = USBCameraManager()

    started = manager.start(2)
    assert started["state"] == "streaming"
    assert started["camera_index"] == 2

    result = manager.read_frame()
    assert result["frame"]["width"] == 32
    assert result["frame"]["height"] == 24
    assert "data" not in result["frame"]
    assert result["jpeg_base64"]

    stopped = manager.stop()
    assert stopped["state"] == "disconnected"
    assert fake.capture.released is True


def test_frame_requires_running_camera():
    manager = USBCameraManager()
    with pytest.raises(RuntimeError, match="Start a camera first"):
        manager.read_frame()


def test_start_rejects_negative_index():
    manager = USBCameraManager()
    with pytest.raises(ValueError, match="zero or greater"):
        manager.start(-1)


def test_failed_camera_open_releases_device(monkeypatch):
    fake = FakeCV2()
    fake.capture = FakeCapture(0)
    fake.capture.isOpened = lambda: False
    # Ensure VideoCapture returns the deliberately failing handle so the test
    # verifies release() on the exact object created by the manager.
    monkeypatch.setattr(fake, "VideoCapture", lambda index: fake.capture)
    monkeypatch.setitem(sys.modules, "cv2", fake)
    monkeypatch.setattr(
        "backend.app.vision.usb_camera.get_settings",
        lambda: SimpleNamespace(vision_capture_width=640, vision_capture_height=480, vision_target_fps=15),
    )
    manager = USBCameraManager()
    with pytest.raises(RuntimeError, match="could not be opened"):
        manager.start(0)
    assert fake.capture.released is True
    assert manager.status()["state"] == "error"
