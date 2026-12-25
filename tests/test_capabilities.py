import asyncio

from backend.app.core.capabilities import get_runtime_capability_context


def test_runtime_capability_context_reports_missing_live_integrations(monkeypatch):
    from backend.app.core import capabilities
    from backend.app.core.config import Settings

    monkeypatch.delenv("WEBOTS_HOME", raising=False)
    monkeypatch.delenv("AURA_WEBOTS_URL", raising=False)
    monkeypatch.delenv("AURA_DEVICE_TOKEN", raising=False)
    # Local developer .env configuration must not leak into the default-state test.
    monkeypatch.delenv("AURA_VISION_DETECTOR_MODEL", raising=False)
    monkeypatch.setattr(capabilities, "get_settings", lambda: Settings(_env_file=None))
    monkeypatch.setattr(capabilities.provider_manager, "availability", lambda: _available())
    monkeypatch.setattr(capabilities.provider_manager, "available_names", lambda: ["ollama"])
    monkeypatch.setattr(capabilities, "_module_available", lambda name: False)

    result = asyncio.run(get_runtime_capability_context())

    assert result["ai"]["providers"] == {"ollama": True}
    assert result["vision"]["live_webcam"] == "requires_opencv_python"
    assert result["vision"]["camera_connection"] == "not_checked_no_live_camera_integration"
    assert result["vision"]["object_detection"] == "model_not_configured"
    assert result["vision"]["packages"] == {"opencv": "missing", "onnxruntime": "missing"}
    assert result["vision"]["detector_model"]["status"] == "not_configured"
    assert result["vision"]["configuration"]["capture_width"] == 640
    assert result["vision"]["configuration"]["capture_height"] == 480
    assert result["vision"]["configuration"]["target_fps"] == 15
    assert result["vision"]["configuration"]["max_queue_size"] == 2
    assert result["vision"]["source_adapters"]["upload"] == "implemented"
    assert result["vision"]["source_adapters"]["usb_camera"] == "requires_opencv_python"
    assert result["vision"]["camera_access"] == "not_started_user_action_required"
    assert result["simulation"]["configured"] is False
    assert result["simulation"]["connected"] is False
    assert result["android"]["device_connected"] is False
    assert result["android"]["device_token_configured"] is False
    assert result["execution"]["physical_actions_enabled"] is False


async def _available():
    return {"ollama": True}
