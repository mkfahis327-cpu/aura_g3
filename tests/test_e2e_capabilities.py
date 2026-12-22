from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.main import app


def test_chat_injects_aura_identity_and_runtime_capabilities(monkeypatch):
    from backend.app.routers import api

    captured = {}
    conversation_id = f"e2e-chat-{uuid4().hex}"

    async def fake_capabilities():
        return {
            "ai": {"default_provider": "ollama", "default_provider_available": True},
            "vision": {"live_webcam": "not_implemented"},
            "simulation": {"connected": False},
        }

    async def fake_generate(request, provider=None):
        if "Create a concise title" in request.messages[-1]["content"]:
            return "AURA Capability Overview"
        captured["messages"] = request.messages
        captured["model"] = request.model
        return "AURA test response"

    monkeypatch.setattr(api, "get_runtime_capability_context", fake_capabilities)
    monkeypatch.setattr(api.provider_manager, "generate", fake_generate)

    with TestClient(app) as client:
        response = client.post(
            "/api/chat",
            json={"message": "What can you do?", "conversation_id": conversation_id},
        )
        assert response.status_code == 200
        assert response.json()["response"] == "AURA test response"
        assert captured["model"]
        system_text = "\n".join(
            item["content"] for item in captured["messages"] if item["role"] == "system"
        )
        assert "Autonomous Understanding, Reasoning and Action" in system_text
        assert "not_implemented" in system_text

        saved = client.get(f"/api/conversations/{conversation_id}/messages")
        assert saved.status_code == 200
        assert [item["role"] for item in saved.json()["messages"]] == ["user", "assistant"]


def test_chat_stream_injects_runtime_capabilities_and_persists_response(monkeypatch):
    from backend.app.routers import api

    captured = {}
    conversation_id = f"e2e-stream-{uuid4().hex}"

    async def fake_capabilities():
        return {"simulation": {"connected": False}}

    async def fake_generate(request, provider=None):
        return "AURA Streaming Overview"

    async def fake_stream(request, provider=None):
        captured["messages"] = request.messages
        yield "AURA "
        yield "streamed response"

    monkeypatch.setattr(api, "get_runtime_capability_context", fake_capabilities)
    monkeypatch.setattr(api.provider_manager, "generate", fake_generate)
    monkeypatch.setattr(api.provider_manager, "stream", fake_stream)

    with TestClient(app) as client:
        response = client.post(
            "/api/chat/stream",
            json={"message": "Stream a response", "conversation_id": conversation_id},
        )
        assert response.status_code == 200
        assert '"token": "AURA "' in response.text
        assert '"done": true' in response.text
        system_text = "\n".join(
            item["content"] for item in captured["messages"] if item["role"] == "system"
        )
        assert "connected" in system_text

        saved = client.get(f"/api/conversations/{conversation_id}/messages")
        assert [item["role"] for item in saved.json()["messages"]] == ["user", "assistant"]
        assert saved.json()["messages"][-1]["content"] == "AURA streamed response"


def test_uploaded_image_route_calls_inspection_adapter(monkeypatch):
    from backend.app.routers import platform

    monkeypatch.setattr(
        platform,
        "record_event",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "backend.app.vision.service.inspect_image",
        lambda path: {"width": 2, "height": 3, "channels": 3, "detector": "none", "objects": []},
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/vision/inspect",
            files={"file": ("sample.png", b"test-image-bytes", "image/png")},
        )
    assert response.status_code == 200
    assert response.json()["width"] == 2
    assert response.json()["detector"] == "none"


def test_voice_routes_call_optional_adapters(monkeypatch, tmp_path):
    from backend.app.routers import platform

    monkeypatch.setattr(platform, "record_event", lambda *args, **kwargs: None)

    class FakeVoiceService:
        def transcribe(self, audio_path):
            assert Path(audio_path).read_bytes() == b"fake-audio"
            return "hello AURA"

        def speak_to_file(self, text, output_path):
            Path(output_path).write_bytes(b"RIFFfake-wav")
            return output_path

    monkeypatch.setattr("backend.app.voice.service.voice_service", FakeVoiceService())

    with TestClient(app) as client:
        transcription = client.post(
            "/api/voice/transcribe",
            files={"file": ("sample.wav", b"fake-audio", "audio/wav")},
        )
        speech = client.post("/api/voice/speak", json={"text": "Hello"})
    assert transcription.status_code == 200
    assert transcription.json() == {"text": "hello AURA"}
    assert speech.status_code == 200
    assert speech.headers["content-type"].startswith("audio/wav")
    assert speech.content == b"RIFFfake-wav"


def test_capability_snapshot_reflects_runtime_configuration(monkeypatch):
    from backend.app.core import capabilities

    async def fake_availability():
        return {"ollama": True, "openai": False}

    monkeypatch.setattr(capabilities.provider_manager, "availability", fake_availability)
    monkeypatch.setattr(capabilities.provider_manager, "available_names", lambda: ["ollama"])
    monkeypatch.setattr(capabilities, "_module_available", lambda name: True)
    monkeypatch.setenv("AURA_DEFAULT_PROVIDER", "ollama")
    monkeypatch.setenv("WEBOTS_HOME", "C:/Webots")
    monkeypatch.setenv("AURA_DEVICE_TOKEN", "test-token")

    with TestClient(app) as client:
        response = client.get("/api/system/capabilities")
        simulation = client.get("/api/simulation/status")

    assert response.status_code == 200
    runtime = response.json()["runtime"]
    assert runtime["ai"]["default_provider_available"] is True
    assert runtime["ai"]["providers"]["openai"] is False
    assert runtime["vision"]["uploaded_image_inspection"] == "available"
    assert runtime["voice"]["speech_to_text_upload"] == "available"
    assert runtime["simulation"]["configured"] is True
    assert runtime["simulation"]["connected"] is False
    assert runtime["android"]["device_token_configured"] is True
    assert simulation.json()["connected"] is False
