import sys
from types import SimpleNamespace

import pytest

from backend.app.vision.models import VisionFrame


class FakeImage:
    shape = (100, 200, 3)


class FakeClassifier:
    def empty(self):
        return False

    def detectMultiScale(self, gray, **kwargs):
        assert kwargs == {
            "scaleFactor": 1.08,
            "minNeighbors": 4,
            "minSize": (24, 24),
        }
        return [(20, 10, 40, 50), (180, 80, 40, 40)]


def install_fake_cv(monkeypatch, rectangles=None):
    classifier = FakeClassifier()
    if rectangles is not None:
        classifier.detectMultiScale = lambda gray, **kwargs: rectangles
    monkeypatch.setattr("pathlib.Path.is_file", lambda self: True)
    cv2 = SimpleNamespace(
        data=SimpleNamespace(haarcascades="fake-cascades/"),
        CascadeClassifier=lambda path: classifier,
        IMREAD_COLOR=1,
        COLOR_BGR2GRAY=2,
        imdecode=lambda data, mode: FakeImage(),
        cvtColor=lambda image, mode: "gray-frame",
        equalizeHist=lambda image: "equalized-frame",
    )
    numpy = SimpleNamespace(uint8="uint8", frombuffer=lambda data, dtype: data)
    monkeypatch.setitem(sys.modules, "cv2", cv2)
    monkeypatch.setitem(sys.modules, "numpy", numpy)
    return classifier


def test_face_detector_returns_normalized_boxes_without_identity(monkeypatch):
    from backend.app.vision.face_detection import OpenCVFaceDetector

    install_fake_cv(monkeypatch)
    detector = OpenCVFaceDetector()
    frame = VisionFrame(source_id="test-camera", width=200, height=100, data=b"jpeg")
    result = detector.detect_frame(frame)

    assert result.task == "face_detection"
    assert result.model == "opencv_haar_frontal_profile"
    assert len(result.faces) == 2
    assert result.faces[0].bbox.model_dump() == {"x1": 0.1, "y1": 0.1, "x2": 0.3, "y2": 0.6}
    assert result.faces[1].bbox.model_dump() == {"x1": 0.9, "y1": 0.8, "x2": 1.0, "y2": 1.0}
    assert result.privacy["raw_frame_persisted"] is False
    assert result.privacy["biometric_template_created"] is False
    assert result.privacy["identity_recognition"] == "not_implemented"
    assert "name" not in result.faces[0].model_dump()


def test_face_detector_handles_no_faces(monkeypatch):
    from backend.app.vision.face_detection import OpenCVFaceDetector

    install_fake_cv(monkeypatch, rectangles=[])
    frame = VisionFrame(source_id="test-camera", width=200, height=100, data=b"jpeg")
    result = OpenCVFaceDetector().detect_frame(frame)
    assert result.faces == []


def test_face_detector_rejects_unreadable_frame(monkeypatch):
    from backend.app.vision.face_detection import OpenCVFaceDetector

    install_fake_cv(monkeypatch)
    monkeypatch.setitem(sys.modules, "cv2", SimpleNamespace(
        data=SimpleNamespace(haarcascades="fake-cascades/"),
        CascadeClassifier=lambda path: FakeClassifier(),
        IMREAD_COLOR=1,
        COLOR_BGR2GRAY=2,
        imdecode=lambda data, mode: None,
        cvtColor=lambda image, mode: "gray",
        equalizeHist=lambda image: "equalized",
    ))
    frame = VisionFrame(source_id="test-camera", width=200, height=100, data=b"bad")
    with pytest.raises(ValueError, match="readable image"):
        OpenCVFaceDetector().detect_frame(frame)


def test_face_detector_requires_opencv(monkeypatch):
    from backend.app.vision.face_detection import OpenCVFaceDetector

    monkeypatch.delitem(sys.modules, "cv2", raising=False)
    import builtins
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "cv2":
            raise ImportError("cv2 unavailable")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    frame = VisionFrame(source_id="test-camera", width=200, height=100, data=b"jpeg")
    with pytest.raises(RuntimeError, match="requires opencv-python"):
        OpenCVFaceDetector().detect_frame(frame)



def test_face_detection_api_requires_explicit_consent():
    import asyncio
    from fastapi import HTTPException
    from backend.app.routers.platform import vision_faces_detect

    with pytest.raises(HTTPException) as exc:
        asyncio.run(vision_faces_detect(file=None, consent=False))
    assert exc.value.status_code == 403


def test_face_detector_uses_yunet_when_available(monkeypatch):
    from backend.app.vision.face_detection import OpenCVFaceDetector

    class FakeYuNet:
        def setInputSize(self, size):
            assert size == (200, 100)

        def detect(self, image):
            return 1, [[20.0, 10.0, 40.0, 50.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.95]]

    monkeypatch.setattr("pathlib.Path.is_file", lambda self: True)
    cv2 = SimpleNamespace(
        FaceDetectorYN_create=lambda *args: FakeYuNet(),
        IMREAD_COLOR=1,
        imdecode=lambda data, mode: FakeImage(),
    )
    numpy = SimpleNamespace(uint8="uint8", frombuffer=lambda data, dtype: data)
    monkeypatch.setitem(sys.modules, "cv2", cv2)
    monkeypatch.setitem(sys.modules, "numpy", numpy)

    frame = VisionFrame(source_id="yunet-camera", width=200, height=100, data=b"jpeg")
    result = OpenCVFaceDetector().detect_frame(frame)

    assert result.model == "opencv_yunet_2026may"
    assert len(result.faces) == 1
    assert result.faces[0].bbox.model_dump() == {
        "x1": 0.1, "y1": 0.1, "x2": 0.3, "y2": 0.6
    }
    assert result.privacy["identity_recognition"] == "not_implemented"
