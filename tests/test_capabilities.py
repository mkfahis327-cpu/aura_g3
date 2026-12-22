import pytest

from backend.app.core.capabilities import get_runtime_capability_context


@pytest.mark.asyncio
async def test_runtime_capability_context_reports_missing_live_integrations(monkeypatch):
    from backend.app.core import capabilities

    monkeypatch.delenv("WEBOTS_HOME", raising=False)
    monkeypatch.delenv("AURA_WEBOTS_URL", raising=False)
    monkeypatch.delenv("AURA_DEVICE_TOKEN", raising=False)
    monkeypatch.setattr(capabilities.provider_manager, "availability", lambda: _available())
    monkeypatch.setattr(capabilities.provider_manager, "available_names", lambda: ["ollama"])
    monkeypatch.setattr(capabilities, "_module_available", lambda name: False)

    result = await get_runtime_capability_context()

    assert result["ai"]["providers"] == {"ollama": True}
    assert result["vision"]["live_webcam"] == "not_implemented"
    assert result["vision"]["camera_connection"] == "not_checked_no_live_camera_integration"
    assert result["simulation"]["configured"] is False
    assert result["simulation"]["connected"] is False
    assert result["android"]["device_connected"] is False
    assert result["android"]["device_token_configured"] is False
    assert result["execution"]["physical_actions_enabled"] is False


async def _available():
    return {"ollama": True}
