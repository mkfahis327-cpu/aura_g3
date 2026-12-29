import os
from backend.app.core.config import get_settings
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException, Header, UploadFile, File, Form, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from backend.app.providers.manager import provider_manager
from backend.app.providers.base import AIRequest
from backend.app.core.identity import with_aura_identity
from backend.app.core.capabilities import get_runtime_capability_context
from backend.app.security.secrets import safe_config_status
from backend.app.agents.registry import registry
from backend.app.agents.orchestrator import orchestrator
from backend.app.world.models import WorldEntity
from backend.app.world.store import upsert_entity, list_entities
from backend.app.observability.audit import record_event, recent_events
from backend.app.integrations.android import record_device_event
from backend.app.vision.scene_understanding import SceneRequest, understand_scene

router=APIRouter(prefix="/api")
class AgentRun(BaseModel):
    goal:str=Field(min_length=1,max_length=4000)
class DeviceEvent(BaseModel):
    device_id:str=Field(min_length=1,max_length=100)
    event_type:str=Field(min_length=1,max_length=100)
    payload:dict=Field(default_factory=dict)
class ProviderRequest(BaseModel):
    provider:str=Field(min_length=1,max_length=40)
    model:str|None=None
    message:str=Field(min_length=1,max_length=10000)
class SpeechRequest(BaseModel):
    text:str=Field(min_length=1,max_length=5000)
class IPCameraRequest(BaseModel):
    uri:str=Field(min_length=1,max_length=2048)

@router.get("/system/capabilities")
async def capabilities():
    return {"product":"AURA","meaning":"Autonomous Understanding, Reasoning and Action",
      "phases":{"1":"Foundation & Local AI Brain","2":"Voice Intelligence","3":"Computer Vision & Visual Intelligence",
      "4":"3D Digital Twin","5":"Simulation & Environment Control","6":"Multi-Agent Intelligence",
      "7":"Android Integration & Proactive Intelligence","8":"Final Integration, Security & Deployment"},
      "providers":await provider_manager.availability(),
      "optional":{"voice":"faster-whisper / pyttsx3","vision":"opencv-python","simulation":"Webots"},
      "runtime":await get_runtime_capability_context()}

@router.get("/providers")
async def providers():
    return {"providers":await provider_manager.availability(),"configured":provider_manager.available_names(),
            "secrets":safe_config_status(),"default":os.getenv("AURA_DEFAULT_PROVIDER","ollama")}

@router.post("/providers/generate")
async def provider_generate(body:ProviderRequest):
    try:
        capabilities=await get_runtime_capability_context()
        answer=await provider_manager.generate(AIRequest(messages=with_aura_identity([{"role":"user","content":body.message}],capabilities),model=body.model),body.provider)
        record_event("provider.generate",{"provider":body.provider})
        return {"provider":body.provider,"model":body.model,"response":answer}
    except (ValueError,KeyError) as exc: raise HTTPException(400,str(exc))
    except Exception as exc: raise HTTPException(502,f"Provider request failed: {type(exc).__name__}")

@router.get("/agents")
async def agents(): return {"agents":registry.list()}

@router.post("/agents/plan")
async def agent_plan(body:AgentRun):
    result=orchestrator.plan(body.goal)
    record_event("agent.plan",{"agent":result["agent"]})
    return result

@router.get("/world/entities")
async def world_entities():
    entities=list_entities()
    return {"entities":entities,"count":len(entities)}

@router.post("/world/entities")
async def world_upsert(body:WorldEntity):
    result=upsert_entity(body)
    record_event("world.entity.upsert",{"id":body.id,"kind":body.kind})
    return result

@router.get("/simulation/status")
async def simulation_status():
    runtime=await get_runtime_capability_context()
    return {**runtime["simulation"],"message":"A Webots controller bridge is required for live simulation state."}

@router.post("/android/events")
async def android_event(body:DeviceEvent,x_aura_device_token:str|None=Header(default=None)):
    expected=os.getenv("AURA_DEVICE_TOKEN")
    if expected and x_aura_device_token!=expected: raise HTTPException(401,"Invalid device token")
    result=record_device_event(body.device_id,body.event_type,body.payload)
    record_event("android.event",{"device_id":body.device_id,"event_type":body.event_type})
    return result

@router.get("/audit")
async def audit(limit:int=50): return {"events":recent_events(limit)}

@router.post("/vision/inspect")
async def vision_inspect(file:UploadFile=File(...)):
    if file.content_type not in ("image/jpeg","image/png","image/webp"): raise HTTPException(415,"Upload a JPEG, PNG or WebP image.")
    suffix=Path(file.filename or "upload.jpg").suffix or ".jpg"
    settings=get_settings()
    data=await file.read(settings.vision_max_upload_bytes + 1)
    if len(data)>settings.vision_max_upload_bytes:
        raise HTTPException(413,f"Image exceeds the configured {settings.vision_max_upload_bytes} byte limit.")
    with tempfile.NamedTemporaryFile(suffix=suffix,delete=False) as tmp:
        tmp.write(data); path=tmp.name
    try:
        from backend.app.vision.service import inspect_image
        result=inspect_image(path)
        record_event("vision.inspect",{"width":result["width"],"height":result["height"]})
        return result
    except (RuntimeError,ValueError) as exc: raise HTTPException(501,str(exc))
    finally: Path(path).unlink(missing_ok=True)

@router.post("/vision/ingest/image")
async def vision_ingest_image(file: UploadFile = File(...)):
    allowed = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed:
        raise HTTPException(415, "Upload a JPEG, PNG or WebP image.")
    settings = get_settings()
    data = await file.read(settings.vision_max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "The uploaded image is empty.")
    if len(data) > settings.vision_max_upload_bytes:
        raise HTTPException(413, f"Image exceeds the configured {settings.vision_max_upload_bytes} byte limit.")
    try:
        from backend.app.vision.service import normalize_image, frame_summary
        result = normalize_image(data)
        record_event("vision.ingest.image", {"width": result["width"], "height": result["height"]})
        return frame_summary(result)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(501 if isinstance(exc, RuntimeError) else 422, str(exc))



@router.get("/vision/detect/status")
def vision_detect_status():
    from backend.app.vision.object_detection import object_detector
    return object_detector.status()


@router.post("/vision/detect/image")
async def vision_detect_image(file: UploadFile = File(...)):
    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(415, "Upload a JPEG, PNG or WebP image.")
    settings = get_settings()
    if "upload" not in settings.vision_source_types:
        raise HTTPException(403, "Uploaded image sources are disabled by AURA_VISION_ALLOWED_SOURCES.")
    data = await file.read(settings.vision_max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "The uploaded image is empty.")
    if len(data) > settings.vision_max_upload_bytes:
        raise HTTPException(413, f"Image exceeds the configured {settings.vision_max_upload_bytes} byte limit.")
    try:
        from backend.app.vision.service import normalize_image
        from backend.app.vision.object_detection import object_detector
        frame_result = normalize_image(data, source_id="upload")
        observation = object_detector.detect_frame(frame_result["frame"])
        record_event("vision.detect.image", {
            "detection_count": len(observation.detections),
            "model": observation.model,
        })
        return observation.model_dump(mode="json")
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))





@router.get("/vision/faces/status")
def vision_faces_status():
    from backend.app.vision.face_detection import face_detector
    return face_detector.status()


@router.post("/vision/faces/detect")
async def vision_faces_detect(
    file: UploadFile = File(...),
    consent: bool = Form(False),
):
    # Face processing is deliberately opt-in on every request; no image is stored.
    if not consent:
        raise HTTPException(403, "Explicit face-detection consent is required for this frame.")
    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(415, "Upload a JPEG, PNG or WebP camera frame.")
    settings = get_settings()
    data = await file.read(settings.vision_max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "The camera frame is empty.")
    if len(data) > settings.vision_max_upload_bytes:
        raise HTTPException(413, f"Frame exceeds the configured {settings.vision_max_upload_bytes} byte limit.")
    try:
        from backend.app.vision.service import normalize_image
        from backend.app.vision.face_detection import face_detector
        frame_result = normalize_image(data, source_id="camera-session")
        observation = face_detector.detect_frame(frame_result["frame"])
        record_event("vision.faces.detect", {
            "face_count": len(observation.faces),
            "source_id": observation.source_id,
            "raw_frame_persisted": False,
        })
        return observation.model_dump(mode="json")
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.post("/vision/scene/understand")
def vision_scene_understand(body: SceneRequest):
    """Compose detector observations into a privacy-conscious scene and world entities."""
    try:
        result = understand_scene(body)
        record_event("vision.scene.understand", {
            "source_id": body.source_id,
            "object_count": result["counts"]["objects"],
            "person_count": result["counts"]["people"],
            "face_location_count": result["counts"]["face_locations"],
            "raw_frame_persisted": False,
        })
        return result
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/vision/pose/status")
def vision_pose_status():
    from backend.app.vision.pose_gesture import pose_gesture_detector
    return pose_gesture_detector.status()


@router.post("/vision/pose/detect")
async def vision_pose_detect(
    file: UploadFile = File(...),
    consent: bool = Form(False),
):
    # Pose processing is user-initiated and frame data is never persisted.
    if not consent:
        raise HTTPException(403, "Explicit pose-detection consent is required for this frame.")
    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(415, "Upload a JPEG, PNG or WebP camera frame.")
    settings = get_settings()
    data = await file.read(settings.vision_max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "The camera frame is empty.")
    if len(data) > settings.vision_max_upload_bytes:
        raise HTTPException(413, f"Frame exceeds the configured {settings.vision_max_upload_bytes} byte limit.")
    try:
        from backend.app.vision.service import normalize_image
        from backend.app.vision.pose_gesture import pose_gesture_detector
        frame_result = normalize_image(data, source_id="camera-session")
        result = pose_gesture_detector.detect_frame(frame_result["frame"])
        record_event("vision.pose.detect", {
            "person_count": result["person_count"],
            "source_id": result["source_id"],
            "frame_persisted": False,
        })
        return result
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/vision/hands/status")
def vision_hands_status():
    from backend.app.vision.hand_gesture import hand_gesture_detector
    return hand_gesture_detector.status()


@router.post("/vision/hands/detect")
async def vision_hands_detect(
    file: UploadFile = File(...),
    consent: bool = Form(False),
):
    # Hand-landmark processing is explicitly opted-in for every frame.
    if not consent:
        raise HTTPException(403, "Explicit hand-detection consent is required for this frame.")
    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(415, "Upload a JPEG, PNG or WebP camera frame.")
    settings = get_settings()
    data = await file.read(settings.vision_max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "The camera frame is empty.")
    if len(data) > settings.vision_max_upload_bytes:
        raise HTTPException(413, f"Frame exceeds the configured {settings.vision_max_upload_bytes} byte limit.")
    try:
        from backend.app.vision.service import normalize_image
        from backend.app.vision.hand_gesture import hand_gesture_detector
        frame_result = normalize_image(data, source_id="camera-session")
        result = hand_gesture_detector.detect_frame(frame_result["frame"])
        record_event("vision.hands.detect", {
            "hand_count": result["hand_count"],
            "source_id": result["source_id"],
            "frame_persisted": False,
        })
        return result
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))



@router.post("/vision/realtime/start")
def vision_realtime_start():
    from backend.app.vision.realtime import realtime_detection_manager
    result = realtime_detection_manager.start()
    record_event("vision.realtime.start", {})
    return result


@router.get("/vision/realtime/status")
def vision_realtime_status():
    from backend.app.vision.realtime import realtime_detection_manager
    return realtime_detection_manager.status()


@router.post("/vision/realtime/frame")
async def vision_realtime_frame(file: UploadFile = File(...)):
    if file.content_type not in {"image/jpeg", "image/png", "image/webp"}:
        raise HTTPException(415, "Upload a JPEG, PNG or WebP image.")
    settings = get_settings()
    if "upload" not in settings.vision_source_types:
        raise HTTPException(403, "Uploaded image sources are disabled by AURA_VISION_ALLOWED_SOURCES.")
    data = await file.read(settings.vision_max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "The uploaded image is empty.")
    if len(data) > settings.vision_max_upload_bytes:
        raise HTTPException(413, f"Image exceeds the configured {settings.vision_max_upload_bytes} byte limit.")
    try:
        from backend.app.vision.service import normalize_image
        from backend.app.vision.realtime import realtime_detection_manager
        frame_result = normalize_image(data, source_id="realtime-upload")
        result = realtime_detection_manager.submit(frame_result["frame"])
        record_event("vision.realtime.submit", {"sequence": result["sequence"]})
        return result
    except RuntimeError as exc:
        raise HTTPException(409 if "not running" in str(exc) else 503, str(exc))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.get("/vision/realtime/latest")
def vision_realtime_latest():
    from backend.app.vision.realtime import realtime_detection_manager
    result = realtime_detection_manager.latest()
    if result is None:
        raise HTTPException(404, "No real-time inference result is available yet.")
    return result


@router.post("/vision/realtime/stop")
def vision_realtime_stop():
    from backend.app.vision.realtime import realtime_detection_manager
    result = realtime_detection_manager.stop()
    record_event("vision.realtime.stop", {})
    return result

@router.post("/vision/ingest/video")
async def vision_ingest_video(file: UploadFile = File(...)):
    allowed = {"video/mp4", "video/webm", "video/quicktime", "video/x-msvideo", "video/avi"}
    if file.content_type not in allowed:
        raise HTTPException(415, "Upload an MP4, WebM, MOV or AVI video.")
    settings = get_settings()
    data = await file.read(settings.vision_max_upload_bytes + 1)
    if not data:
        raise HTTPException(400, "The uploaded video is empty.")
    if len(data) > settings.vision_max_upload_bytes:
        raise HTTPException(413, f"Video exceeds the configured {settings.vision_max_upload_bytes} byte limit.")
    suffix = Path(file.filename or "upload.mp4").suffix.lower()
    if suffix not in {".mp4", ".webm", ".mov", ".avi"}:
        suffix = ".mp4"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        from backend.app.vision.service import ingest_video, frame_summary
        result = ingest_video(
            path,
            frame_interval_ms=settings.vision_video_frame_interval_ms,
            max_frames=settings.vision_video_max_frames,
        )
        result["frames"] = [frame_summary(item) for item in result["frames"]]
        record_event("vision.ingest.video", {"frame_count": result["frame_count"]})
        return result
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(501 if isinstance(exc, RuntimeError) else 422, str(exc))
    finally:
        Path(path).unlink(missing_ok=True)


@router.get("/vision/usb/status")
def vision_usb_status():
    from backend.app.vision.usb_camera import usb_camera_manager
    return usb_camera_manager.status()


@router.post("/vision/usb/start")
def vision_usb_start(camera_index: int = 0):
    if camera_index < 0:
        raise HTTPException(422, "camera_index must be zero or greater.")
    settings = get_settings()
    if "usb_camera" not in settings.vision_source_types:
        raise HTTPException(403, "USB camera sources are disabled by AURA_VISION_ALLOWED_SOURCES.")
    try:
        from backend.app.vision.usb_camera import usb_camera_manager
        result = usb_camera_manager.start(camera_index)
        record_event("vision.usb.start", {"camera_index": camera_index})
        return result
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))


@router.get("/vision/usb/frame")
def vision_usb_frame():
    try:
        from backend.app.vision.usb_camera import usb_camera_manager
        return usb_camera_manager.read_frame()
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))


@router.post("/vision/usb/stop")
def vision_usb_stop():
    from backend.app.vision.usb_camera import usb_camera_manager
    result = usb_camera_manager.stop()
    record_event("vision.usb.stop", {})
    return result


@router.get("/vision/ip/status")
def vision_ip_status():
    from backend.app.vision.ip_camera import ip_camera_manager
    return ip_camera_manager.status()


@router.post("/vision/ip/start")
def vision_ip_start(body: IPCameraRequest):
    settings = get_settings()
    if "ip_camera" not in settings.vision_source_types:
        raise HTTPException(403, "IP camera sources are disabled by AURA_VISION_ALLOWED_SOURCES.")
    try:
        from backend.app.vision.ip_camera import ip_camera_manager
        result = ip_camera_manager.start(body.uri)
        record_event("vision.ip.start", {"source_id": result["source_id"]})
        return result
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))


@router.get("/vision/ip/frame")
def vision_ip_frame():
    try:
        from backend.app.vision.ip_camera import ip_camera_manager
        return ip_camera_manager.read_frame()
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))


@router.post("/vision/ip/stop")
def vision_ip_stop():
    from backend.app.vision.ip_camera import ip_camera_manager
    result = ip_camera_manager.stop()
    record_event("vision.ip.stop", {})
    return result


@router.get("/voice/commands")
async def voice_commands():
    """Return configurable voice command phrases from the backend environment."""
    settings = get_settings()
    return {
        "sleep": settings.voice_command_sleep.strip(),
        "stop": settings.voice_command_stop.strip(),
        "read_aloud": settings.voice_command_read_aloud.strip(),
    }


@router.get("/voice/wake-word")
async def wake_word_config():
    model = os.getenv("AURA_WAKE_WORD_MODEL", "hey_jarvis").strip().lower()
    return {
        "model": model,
        "phrase": "Hey Jarvis" if model == "hey_jarvis" else model.replace("_", " ").title(),
        "engine": "openWakeWord",
        "offline": True,
    }


_wake_detectors = {}
_wake_detector_lock = __import__("threading").Lock()


def _load_wake_detector(model_name: str):
    # Cache the model: downloading and initializing it on every connection is slow.
    with _wake_detector_lock:
        if model_name not in _wake_detectors:
            from openwakeword.model import Model
            from openwakeword.utils import download_models
            download_models([f"{model_name}_v0.1"])
            _wake_detectors[model_name] = Model(
                wakeword_models=[model_name],
                inference_framework="onnx",
            )
        return _wake_detectors[model_name]


@router.websocket("/voice/wake")
async def voice_wake_listener(websocket: WebSocket):
    await websocket.accept()
    model_name = os.getenv("AURA_WAKE_WORD_MODEL", "hey_jarvis").strip().lower()
    threshold = float(os.getenv("AURA_WAKE_WORD_THRESHOLD", "0.45"))
    try:
        import asyncio
        import numpy as np
        await websocket.send_json({"event": "loading", "message": "Preparing offline Hey Jarvis model…"})
        detector = await asyncio.to_thread(_load_wake_detector, model_name)
        # The detector is cached between WebSocket sessions. Clear its rolling
        # audio-feature and prediction buffers so a previous "Hey Jarvis"
        # cannot trigger immediately after re-enabling or refreshing the UI.
        await asyncio.to_thread(detector.reset)
        await websocket.send_json({"event": "ready", "model": model_name})
        frame_count = 0
        while True:
            frame = await websocket.receive_bytes()
            if not frame:
                continue
            audio = np.frombuffer(frame, dtype=np.int16)
            if audio.size != 1280:
                continue
            # Read the raw model confidence. openWakeWord's patience
            # post-processing can suppress scores in streaming use; apply
            # AURA's activation threshold ourselves instead.
            predictions = detector.predict(audio)
            score = float(predictions.get(model_name, 0.0))
            frame_count += 1
            if frame_count % 25 == 0:
                rms = float(np.sqrt(np.mean(audio.astype(np.float32) ** 2)))
                peak = int(np.max(np.abs(audio.astype(np.int32))))
                await websocket.send_json({
                    "event": "audio_level",
                    "rms": round(rms / 32768.0, 4),
                    "peak": round(peak / 32768.0, 4),
                    "score": round(score, 4),
                })
            if score >= threshold:
                await websocket.send_json({
                    "event": "wake_detected",
                    "phrase": "Hey Jarvis" if model_name == "hey_jarvis" else model_name,
                    "score": round(score, 3),
                })
                break
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await websocket.send_json({
                "event": "error",
                "message": f"Wake-word detector failed: {type(exc).__name__}: {exc}",
            })
            await websocket.close(code=1011)
        except Exception:
            pass


@router.websocket("/voice/transcribe/stream")
async def voice_transcribe_stream(websocket: WebSocket):
    """Receive 16 kHz mono PCM16 frames and return live Whisper updates."""
    await websocket.accept()
    try:
        import asyncio
        import numpy as np
        from backend.app.voice.service import voice_service

        await websocket.send_json({"event": "ready"})
        chunks = []
        total_samples = 0
        last_decode_samples = 0
        latest_text = ""

        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break

            if message.get("text") is not None:
                try:
                    control = __import__("json").loads(message["text"])
                except (TypeError, ValueError):
                    continue
                if control.get("event") == "stop":
                    if total_samples >= 16000:
                        audio = np.concatenate(chunks).astype(np.float32) / 32768.0
                        final_text = await asyncio.to_thread(voice_service.transcribe_samples, audio)
                        await websocket.send_json({"event": "final", "text": final_text})
                    else:
                        await websocket.send_json({"event": "final", "text": latest_text})
                    break
                continue

            raw = message.get("bytes")
            if not raw:
                continue
            frame = np.frombuffer(raw, dtype=np.int16)
            if frame.size != 1280:
                continue
            chunks.append(frame.copy())
            total_samples += frame.size

            # Decode after the first 2.4 seconds, then every 1.6 seconds.
            # Whisper receives the accumulated utterance so interim text can
            # be corrected as more context arrives.
            if total_samples >= 38400 and total_samples - last_decode_samples >= 25600:
                audio = np.concatenate(chunks).astype(np.float32) / 32768.0
                partial = await asyncio.to_thread(voice_service.transcribe_samples, audio)
                last_decode_samples = total_samples
                if partial and partial != latest_text:
                    latest_text = partial
                    await websocket.send_json({"event": "partial", "text": latest_text})

    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await websocket.send_json({
                "event": "error",
                "message": f"Live transcription failed: {type(exc).__name__}: {exc}",
            })
            await websocket.close(code=1011)
        except Exception:
            pass


@router.post("/voice/transcribe")
async def voice_transcribe(file:UploadFile=File(...)):
    data=await file.read()
    if not data or len(data)>25_000_000: raise HTTPException(413,"Audio is empty or exceeds 25 MB.")
    suffix=Path(file.filename or "audio.wav").suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix,delete=False) as tmp:
        tmp.write(data); path=tmp.name
    try:
        from backend.app.voice.service import voice_service
        text=voice_service.transcribe(path)
        record_event("voice.transcribe",{"characters":len(text)})
        return {"text":text}
    except RuntimeError as exc: raise HTTPException(501,str(exc))
    finally: Path(path).unlink(missing_ok=True)

@router.post("/voice/speak")
async def voice_speak(body:SpeechRequest):
    output=Path(tempfile.gettempdir())/f"aura-tts-{os.getpid()}.wav"
    try:
        from backend.app.voice.service import voice_service
        voice_service.speak_to_file(body.text,str(output))
        return FileResponse(output,media_type="audio/wav",filename="aura-response.wav",background=None)
    except RuntimeError as exc: raise HTTPException(501,str(exc))
