"""Build a truthful, request-time snapshot of AURA runtime capabilities."""

import importlib.util
import os

from backend.app.core.config import get_settings
from backend.app.providers.manager import provider_manager


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


async def get_runtime_capability_context() -> dict:
    """Report installed/configured integrations without probing cameras or loading models."""
    settings = get_settings()
    provider_status = await provider_manager.availability()
    default_provider = os.getenv("AURA_DEFAULT_PROVIDER", "ollama")
    webots_configured = bool(os.getenv("WEBOTS_HOME") or os.getenv("AURA_WEBOTS_URL"))
    device_token_configured = bool(os.getenv("AURA_DEVICE_TOKEN", "").strip())

    cv_available = _module_available("cv2")
    onnx_available = _module_available("onnxruntime")
    stt_available = _module_available("faster_whisper")
    tts_available = _module_available("pyttsx3")

    detector_path = settings.vision_detector_model_path
    detector_configured = detector_path is not None
    detector_file_present = bool(detector_path and detector_path.is_file())
    detector_ready = detector_file_present and onnx_available

    return {
        "ai": {
            "providers": provider_status,
            "configured_providers": provider_manager.available_names(),
            "default_provider": default_provider,
            "default_provider_available": bool(provider_status.get(default_provider, False)),
        },
        "vision": {
            "uploaded_image_inspection": "available" if cv_available else "requires_opencv_python",
            "live_webcam": "available" if cv_available else "requires_opencv_python",
            "camera_connection": "not_checked_no_live_camera_integration",
            "object_detection": "available" if detector_ready else "requires_onnxruntime" if detector_file_present else "model_not_configured" if not detector_configured else "model_file_missing",
            "face_detection": "available" if cv_available else "requires_opencv_python",
            "face_recognition": "not_implemented_opt_in_only",
            "packages": {
                "opencv": "installed" if cv_available else "missing",
                "onnxruntime": "installed" if onnx_available else "missing",
            },
            "detector_model": {
                "configured": detector_configured,
                "file_present": detector_file_present,
                "path": str(detector_path) if detector_path else None,
                "runtime_available": onnx_available,
                "status": (
                    "ready_to_load"
                    if detector_ready
                    else "onnxruntime_missing"
                    if detector_file_present and not onnx_available
                    else "configured_file_missing"
                    if detector_configured
                    else "not_configured"
                ),
                "lazy_loading": True,
                "supported_formats": ["yolov5_onnx", "yolov8_onnx"],
            },
            "configuration": {
                "capture_width": settings.vision_capture_width,
                "capture_height": settings.vision_capture_height,
                "target_fps": settings.vision_target_fps,
                "inference_interval_ms": settings.vision_inference_interval_ms,
                "max_queue_size": settings.vision_max_queue_size,
                "max_upload_bytes": settings.vision_max_upload_bytes,
                "model_directory": str(settings.vision_model_directory),
                "detector_input_size": settings.vision_detector_input_size,
                "detector_confidence": settings.vision_detector_confidence,
                "detector_iou": settings.vision_detector_iou,
                "detector_max_detections": settings.vision_detector_max_detections,
                "allowed_sources": settings.vision_source_types,
            },
            "source_adapters": {
                "upload": "implemented",
                "usb_camera": "implemented" if cv_available else "requires_opencv_python",
                "ip_camera": "implemented" if cv_available else "requires_opencv_python",
                "android_camera": "not_implemented",
                "simulation": "not_implemented",
            },
            "camera_access": "not_started_user_action_required",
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
                "live_webcam_capture_requires_camera_permission_and_device",
                "live_microphone_capture",
                "Webots_controller_bridge_and_connected_simulation",
                "authenticated_Android_device_connection",
                "physical_robot_or_actuator_integration",
            ],
            "physical_actions_enabled": False,
        },
    }
