"""Build a truthful, request-time snapshot of AURA runtime capabilities."""

import importlib.util
import os

from backend.app.providers.manager import provider_manager


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


async def get_runtime_capability_context() -> dict:
    """Return verified configuration and integration status; never probe devices implicitly."""
    provider_status = await provider_manager.availability()
    default_provider = os.getenv("AURA_DEFAULT_PROVIDER", "ollama")
    webots_configured = bool(os.getenv("WEBOTS_HOME") or os.getenv("AURA_WEBOTS_URL"))
    device_token_configured = bool(os.getenv("AURA_DEVICE_TOKEN", "").strip())
    cv_available = _module_available("cv2")
    stt_available = _module_available("faster_whisper")
    tts_available = _module_available("pyttsx3")

    return {
        "ai": {
            "providers": provider_status,
            "configured_providers": provider_manager.available_names(),
            "default_provider": default_provider,
            "default_provider_available": bool(provider_status.get(default_provider, False)),
        },
        "vision": {
            "uploaded_image_inspection": "available" if cv_available else "requires_opencv_python",
            "live_webcam": "not_implemented",
            "camera_connection": "not_checked_no_live_camera_integration",
            "object_detection": "not_configured",
        },
        "voice": {
            "speech_to_text_upload": "available" if stt_available else "requires_faster_whisper",
            "text_to_speech": "available" if tts_available else "requires_pyttsx3",
            "live_microphone_capture": "not_implemented",
        },
        "simulation": {
            "engine": "Webots",
            "configured": webots_configured,
            "connected": False,
            "status": "controller_bridge_required",
        },
        "android": {
            "event_api": "implemented",
            "device_connected": False,
            "device_token_configured": device_token_configured,
            "status": "not_connected" if device_token_configured else "device_token_not_configured",
        },
        "execution": {
            "available_now": [
                "generate_text_with_available_ai_provider",
                "create_agent_plans",
                "store_and_retrieve_world_entities",
                "inspect_uploaded_images" if cv_available else "image_inspection_requires_opencv_python",
            ],
            "requires_setup": [
                "live_webcam_capture_and_object_detection",
                "live_microphone_capture",
                "Webots_controller_bridge_and_connected_simulation",
                "authenticated_Android_device_connection",
                "physical_robot_or_actuator_integration",
            ],
            "physical_actions_enabled": False,
        },
    }
