import sys
from types import SimpleNamespace

import numpy as np
import pytest

from backend.app.core.config import Settings
from backend.app.vision.models import PixelEncoding, VisionFrame
from backend.app.vision.object_detection import ONNXObjectDetector


class FakeSession:
    def __init__(self, output, shape=(1, 3, 64, 64)):
        self.output = output
        self.input_shape = shape
        self.last_tensor = None

    def get_inputs(self):
        return [SimpleNamespace(name="images", shape=self.input_shape)]

    def run(self, _names, inputs):
        self.last_tensor = inputs["images"]
        return [self.output]


class FakeCV2:
    IMREAD_COLOR = 1

    def imdecode(self, _buffer, _mode):
        return np.zeros((100, 200, 3), dtype=np.uint8)

    def resize(self, image, size):
        return np.zeros((size[1], size[0], 3), dtype=np.uint8)


def _frame():
    return VisionFrame(
        source_id="upload", width=200, height=100,
        encoding=PixelEncoding.BGR, data=b"jpeg-bytes",
    )


def _settings(tmp_path, monkeypatch, **kwargs):
    model = tmp_path / "detector.onnx"
    model.write_bytes(b"fake-onnx")
    settings = Settings(
        _env_file=None,
        vision_detector_model=str(model),
        vision_detector_confidence=0.25,
        vision_detector_iou=0.45,
        **kwargs,
    )
    monkeypatch.setattr("backend.app.vision.object_detection.get_settings", lambda: settings)
    return model


def _onnx_module(session):
    return SimpleNamespace(
        InferenceSession=lambda *_args, **_kwargs: session,
    )


def test_yolov8_onnx_inference_returns_normalized_detection(tmp_path, monkeypatch):
    output = np.zeros((1, 84, 1), dtype=np.float32)
    output[0, 0:4, 0] = [32, 32, 20, 20]
    output[0, 4, 0] = 0.92
    session = FakeSession(output)
    _settings(tmp_path, monkeypatch)
    monkeypatch.setitem(sys.modules, "onnxruntime", _onnx_module(session))
    monkeypatch.setitem(sys.modules, "cv2", FakeCV2())

    result = ONNXObjectDetector().detect_frame(_frame())

    assert result.task == "object_detection"
    assert result.status.value == "completed"
    assert len(result.detections) == 1
    assert result.detections[0].label == "person"
    assert result.detections[0].confidence == pytest.approx(0.92)
    assert result.detections[0].bbox.x1 == pytest.approx(0.34375)
    assert result.detections[0].bbox.x2 == pytest.approx(0.65625)
    assert result.image_width == 200
    assert result.image_height == 100
    assert session.last_tensor.shape == (1, 3, 64, 64)


def test_yolov8_normalized_coordinates_are_scaled_before_unletterboxing(tmp_path, monkeypatch):
    # This export returns normalized cx, cy, width, height in [0, 1].
    output = np.zeros((1, 84, 1), dtype=np.float32)
    output[0, 0:4, 0] = [0.50, 0.50, 0.40, 0.40]
    output[0, 4, 0] = 0.92
    session = FakeSession(output)
    _settings(tmp_path, monkeypatch)
    monkeypatch.setitem(sys.modules, "onnxruntime", _onnx_module(session))
    monkeypatch.setitem(sys.modules, "cv2", FakeCV2())

    result = ONNXObjectDetector().detect_frame(_frame())

    assert len(result.detections) == 1
    detection = result.detections[0]
    assert detection.label == "person"
    assert detection.confidence == pytest.approx(0.92)
    # 200x100 image is letterboxed into 64x64: scale=.32, vertical pad=16.
    assert detection.bbox.x1 == pytest.approx(0.30)
    assert detection.bbox.x2 == pytest.approx(0.70)
    assert detection.bbox.y1 == pytest.approx(0.10)
    assert detection.bbox.y2 == pytest.approx(0.90)


def test_yolov5_nhwc_input_layout_is_preprocessed_correctly(tmp_path, monkeypatch):
    output = np.zeros((1, 1, 85), dtype=np.float32)
    output[0, 0, :5] = [32, 32, 20, 20, 0.5]
    output[0, 0, 5] = 0.8
    session = FakeSession(output, shape=(1, 64, 64, 3))
    _settings(tmp_path, monkeypatch)
    monkeypatch.setitem(sys.modules, "onnxruntime", _onnx_module(session))
    monkeypatch.setitem(sys.modules, "cv2", FakeCV2())

    result = ONNXObjectDetector().detect_frame(_frame())

    assert len(result.detections) == 1
    assert session.last_tensor.shape == (1, 64, 64, 3)


def test_yolov5_onnx_applies_objectness_to_class_score(tmp_path, monkeypatch):
    output = np.zeros((1, 1, 85), dtype=np.float32)
    output[0, 0, :5] = [32, 32, 20, 20, 0.5]
    output[0, 0, 5] = 0.8
    session = FakeSession(output)
    _settings(tmp_path, monkeypatch)
    monkeypatch.setitem(sys.modules, "onnxruntime", _onnx_module(session))
    monkeypatch.setitem(sys.modules, "cv2", FakeCV2())

    result = ONNXObjectDetector().detect_frame(_frame())

    assert len(result.detections) == 1
    assert result.detections[0].confidence == pytest.approx(0.4)


def test_detector_requires_explicit_model_configuration(monkeypatch):
    monkeypatch.delenv("AURA_VISION_DETECTOR_MODEL", raising=False)
    settings = Settings(_env_file=None)
    monkeypatch.setattr("backend.app.vision.object_detection.get_settings", lambda: settings)

    with pytest.raises(RuntimeError, match="not configured"):
        ONNXObjectDetector().detect_frame(_frame())


def test_detector_reports_missing_model_file(tmp_path, monkeypatch):
    settings = Settings(_env_file=None, vision_detector_model=str(tmp_path / "missing.onnx"))
    monkeypatch.setattr("backend.app.vision.object_detection.get_settings", lambda: settings)

    with pytest.raises(RuntimeError, match="does not exist"):
        ONNXObjectDetector().detect_frame(_frame())


def test_detector_reports_missing_onnxruntime(tmp_path, monkeypatch):
    _settings(tmp_path, monkeypatch)
    monkeypatch.setitem(sys.modules, "onnxruntime", None)

    with pytest.raises(RuntimeError, match="ONNX Runtime is required"):
        ONNXObjectDetector().detect_frame(_frame())


def test_detector_rejects_unreadable_frame(tmp_path, monkeypatch):
    _settings(tmp_path, monkeypatch)
    session = FakeSession(np.zeros((1, 84, 1), dtype=np.float32))
    monkeypatch.setitem(sys.modules, "onnxruntime", _onnx_module(session))

    fake_cv2 = FakeCV2()
    fake_cv2.imdecode = lambda *_args: None
    monkeypatch.setitem(sys.modules, "cv2", fake_cv2)

    with pytest.raises(ValueError, match="readable image"):
        ONNXObjectDetector().detect_frame(_frame())


def test_detector_status_does_not_load_model(tmp_path, monkeypatch):
    model = tmp_path / "model.onnx"
    model.write_bytes(b"fake")
    settings = Settings(_env_file=None, vision_detector_model=str(model))
    monkeypatch.setattr("backend.app.vision.object_detection.get_settings", lambda: settings)
    detector = ONNXObjectDetector()

    status = detector.status()

    assert status["configured"] is True
    assert status["model_file_present"] is True
    assert status["loaded"] is False



def test_yolov5_three_scale_raw_nhwc_outputs_are_decoded(tmp_path, monkeypatch):
    # Simulate raw YOLOv5 heads at strides 8, 16 and 32 for a 640px input.
    # One strong person candidate is placed at the center of the 80x80 head.
    heads = [
        np.full((1, 80, 80, 255), -20.0, dtype=np.float32),
        np.full((1, 40, 40, 255), -20.0, dtype=np.float32),
        np.full((1, 20, 20, 255), -20.0, dtype=np.float32),
    ]
    candidate = heads[0].reshape(1, 80, 80, 3, 85)
    candidate[0, 40, 40, 0, :5] = [0.0, 0.0, 0.0, 0.0, 10.0]
    candidate[0, 40, 40, 0, 5] = 10.0
    session = FakeSession(heads[0], shape=(1, 640, 640, 3))
    session.run = lambda _names, _inputs: heads
    _settings(tmp_path, monkeypatch, vision_detector_input_size=640)
    monkeypatch.setitem(sys.modules, "onnxruntime", _onnx_module(session))
    monkeypatch.setitem(sys.modules, "cv2", FakeCV2())

    result = ONNXObjectDetector().detect_frame(_frame())

    assert len(result.detections) == 1
    detection = result.detections[0]
    assert detection.label == "person"
    assert detection.confidence > 0.99
    # The decoded grid-cell center maps to x=324/640 in the letterboxed input.
    assert detection.bbox.x1 == pytest.approx(0.4984375, abs=0.002)
    assert detection.bbox.x2 == pytest.approx(0.5140625, abs=0.002)
