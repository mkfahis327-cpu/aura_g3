import pytest

from pydantic import ValidationError

from backend.app.core.config import Settings


def test_vision_settings_have_cpu_friendly_defaults(monkeypatch):
    monkeypatch.delenv("AURA_VISION_DETECTOR_MODEL", raising=False)
    settings = Settings(_env_file=None)

    assert settings.vision_capture_width == 640
    assert settings.vision_capture_height == 480
    assert settings.vision_target_fps == 15
    assert settings.vision_inference_interval_ms == 200
    assert settings.vision_max_queue_size == 2
    assert settings.vision_max_upload_bytes == 10 * 1024 * 1024
    assert settings.vision_detector_model_path is None
    assert settings.vision_detector_labels_path is None
    assert settings.vision_detector_input_size == 640
    assert settings.vision_detector_confidence == 0.25
    assert settings.vision_detector_iou == 0.45
    assert settings.vision_detector_max_detections == 100
    assert settings.vision_source_types == [
        "upload", "usb_camera", "ip_camera", "android_camera", "simulation"
    ]


def test_vision_settings_accept_environment_overrides(monkeypatch):
    monkeypatch.setenv("AURA_VISION_CAPTURE_WIDTH", "1280")
    monkeypatch.setenv("AURA_VISION_CAPTURE_HEIGHT", "720")
    monkeypatch.setenv("AURA_VISION_TARGET_FPS", "24")
    monkeypatch.setenv("AURA_VISION_MAX_QUEUE_SIZE", "4")
    monkeypatch.setenv("AURA_VISION_ALLOWED_SOURCES", "upload,usb_camera")
    monkeypatch.setenv("AURA_VISION_DETECTOR_MODEL", "models/custom.onnx")
    monkeypatch.setenv("AURA_VISION_DETECTOR_LABELS", "models/custom.txt")
    monkeypatch.setenv("AURA_VISION_DETECTOR_CONFIDENCE", "0.4")

    settings = Settings(_env_file=None)

    assert settings.vision_capture_width == 1280
    assert settings.vision_capture_height == 720
    assert settings.vision_target_fps == 24
    assert settings.vision_max_queue_size == 4
    assert settings.vision_source_types == ["upload", "usb_camera"]
    assert settings.vision_detector_model_path.name == "custom.onnx"
    assert settings.vision_detector_labels_path.name == "custom.txt"
    assert settings.vision_detector_confidence == 0.4


@pytest.mark.parametrize(
    "field,value",
    [
        ("vision_capture_width", 100),
        ("vision_capture_height", 5000),
        ("vision_target_fps", 0),
        ("vision_max_queue_size", 0),
        ("vision_max_upload_bytes", 0),
    ],
)
def test_vision_settings_reject_out_of_range_values(field, value):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field: value})


def test_vision_settings_do_not_initialize_camera_or_load_models(monkeypatch):
    monkeypatch.delenv("AURA_VISION_DETECTOR_MODEL", raising=False)
    settings = Settings(_env_file=None)

    # Configuration is declarative only; source adapters own device/model lifecycle.
    assert settings.vision_detector_model_path is None
    assert settings.vision_capture_width == 640


@pytest.mark.parametrize(
    "field,value",
    [
        ("vision_detector_input_size", 100),
        ("vision_detector_confidence", 1.5),
        ("vision_detector_iou", 0),
        ("vision_detector_max_detections", 0),
    ],
)
def test_detector_settings_reject_out_of_range_values(field, value):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field: value})
