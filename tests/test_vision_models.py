import pytest
from pydantic import ValidationError

from backend.app.vision.models import (
    BoundingBox,
    ObservationStatus,
    PixelEncoding,
    VisionDetection,
    VisionFrame,
    VisionObservation,
    VisionSource,
    VisionSourceState,
    VisionSourceType,
)


def test_usb_camera_source_requires_non_negative_index():
    source = VisionSource(source_id="webcam-0", source_type=VisionSourceType.USB_CAMERA, camera_index=0)
    assert source.state == VisionSourceState.DISCONNECTED
    with pytest.raises(ValidationError):
        VisionSource(source_id="webcam", source_type=VisionSourceType.USB_CAMERA)


def test_network_camera_source_requires_uri():
    with pytest.raises(ValidationError):
        VisionSource(source_id="ip-cam", source_type=VisionSourceType.IP_CAMERA)
    source = VisionSource(source_id="ip-cam", source_type=VisionSourceType.IP_CAMERA, uri="rtsp://camera.local/stream")
    assert source.uri.startswith("rtsp://")


def test_bounding_box_requires_normalized_ordered_coordinates():
    box = BoundingBox(x1=0.1, y1=0.2, x2=0.8, y2=0.9)
    assert box.x2 > box.x1
    with pytest.raises(ValidationError):
        BoundingBox(x1=0.8, y1=0.2, x2=0.1, y2=0.9)
    with pytest.raises(ValidationError):
        BoundingBox(x1=-0.1, y1=0.2, x2=0.8, y2=0.9)


def test_frame_metadata_is_serializable_without_raw_pixel_bytes():
    frame = VisionFrame(
        source_id="upload-1",
        width=640,
        height=480,
        encoding=PixelEncoding.RGB,
        data=b"pixel-data",
    )
    serialized = frame.model_dump()
    assert serialized["width"] == 640
    assert "data" not in serialized


def test_detection_confidence_and_box_are_validated():
    detection = VisionDetection(
        label="person",
        confidence=0.95,
        bbox={"x1": 0.1, "y1": 0.1, "x2": 0.4, "y2": 0.9},
    )
    assert detection.label == "person"
    with pytest.raises(ValidationError):
        VisionDetection(label="person", confidence=1.5, bbox={"x1": 0, "y1": 0, "x2": 1, "y2": 1})


def test_observation_requires_error_for_failed_status():
    with pytest.raises(ValidationError):
        VisionObservation(
            source_id="cam-1",
            task="object_detection",
            model="test-model",
            status=ObservationStatus.FAILED,
        )
    observation = VisionObservation(
        source_id="cam-1",
        task="object_detection",
        model="test-model",
        status=ObservationStatus.FAILED,
        error="Camera frame unavailable",
    )
    assert observation.error == "Camera frame unavailable"


def test_observation_accepts_detection_results():
    observation = VisionObservation(
        source_id="cam-1",
        task="object_detection",
        model="detector-test",
        detections=[{
            "label": "car",
            "confidence": 0.88,
            "bbox": {"x1": 0.2, "y1": 0.2, "x2": 0.7, "y2": 0.8},
        }],
        processing_ms=12.5,
        image_width=1280,
        image_height=720,
    )
    assert observation.detections[0].label == "car"
    assert observation.processing_ms == 12.5
