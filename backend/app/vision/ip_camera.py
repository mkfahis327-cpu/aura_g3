"""Explicitly managed IP/RTSP camera source with redacted diagnostics."""
from __future__ import annotations

import base64
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit

from backend.app.core.config import get_settings
from backend.app.vision.models import PixelEncoding, VisionFrame, VisionSource, VisionSourceState, VisionSourceType


def validate_camera_uri(uri: str) -> tuple[str, str]:
    value = uri.strip()
    if not value or len(value) > 2048:
        raise ValueError("Camera URI is required and must be at most 2048 characters.")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Camera URI is malformed.") from exc
    if parsed.scheme.lower() not in {"rtsp", "rtsps", "http", "https"} or not parsed.hostname:
        raise ValueError("Use a valid rtsp://, rtsps://, http:// or https:// camera URL.")
    if parsed.username and not parsed.password:
        raise ValueError("If the camera URI includes a username, include its password too.")
    host = parsed.hostname
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    safe_uri = f"{parsed.scheme.lower()}://{host}" + (f":{port}" if port else "")
    return value, safe_uri


class IPCameraManager:
    def __init__(self):
        self._lock = threading.RLock()
        self._capture = None
        self._source: VisionSource | None = None
        self._uri: str | None = None
        self._diagnostics: dict = {"connected": False, "last_error": None}

    def status(self) -> dict:
        with self._lock:
            source = self._source.model_dump(mode="json") if self._source else {
                "source_id": "ip-camera", "source_type": "ip_camera",
                "state": "disconnected", "uri": None,
            }
            return {**source, "diagnostics": dict(self._diagnostics)}

    def start(self, uri: str) -> dict:
        value, safe_uri = validate_camera_uri(uri)
        with self._lock:
            if self._capture is not None:
                if self._uri == value:
                    return self.status()
                self.stop()
            source = VisionSource(
                source_id="ip-camera", source_type=VisionSourceType.IP_CAMERA,
                state=VisionSourceState.CONNECTING, uri=safe_uri, label="IP Camera",
            )
            self._source = source
            self._uri = value
            started = time.monotonic()
            try:
                import cv2
                settings = get_settings()
                capture = cv2.VideoCapture(value)
                if not capture.isOpened():
                    capture.release()
                    raise RuntimeError("IP camera connection failed. Check the URL, credentials, network and camera stream settings.")
                capture.set(cv2.CAP_PROP_FRAME_WIDTH, settings.vision_capture_width)
                capture.set(cv2.CAP_PROP_FRAME_HEIGHT, settings.vision_capture_height)
                capture.set(cv2.CAP_PROP_FPS, settings.vision_target_fps)
                ok, frame = capture.read()
                if not ok or frame is None:
                    capture.release()
                    raise RuntimeError("IP camera connected but did not return a video frame. Check the stream path and codec.")
                self._capture = capture
                self._source = source.model_copy(update={"state": VisionSourceState.STREAMING})
                self._diagnostics = {
                    "connected": True, "last_error": None,
                    "connect_time_ms": round((time.monotonic() - started) * 1000, 2),
                    "backend": self._backend_name(capture),
                }
                return self.status()
            except ImportError as exc:
                self._source = source.model_copy(update={"state": VisionSourceState.ERROR})
                self._diagnostics = {"connected": False, "last_error": "Install opencv-python to use an IP camera."}
                self._uri = None
                raise RuntimeError("Install opencv-python to use an IP camera.") from exc
            except RuntimeError as exc:
                self._source = source.model_copy(update={"state": VisionSourceState.ERROR})
                self._diagnostics = {"connected": False, "last_error": str(exc)}
                self._uri = None
                raise

    @staticmethod
    def _backend_name(capture) -> str | None:
        try:
            return str(capture.getBackendName())
        except Exception:
            return None

    def read_frame(self) -> dict:
        with self._lock:
            if self._capture is None or self._source is None:
                raise RuntimeError("No IP camera is running. Start a camera first.")
            ok, image = self._capture.read()
            if not ok or image is None:
                self._diagnostics.update({"connected": False, "last_error": "IP camera frame capture failed."})
                raise RuntimeError("IP camera frame capture failed. Check network stability and stream availability.")
            import cv2
            height, width = image.shape[:2]
            encoded_ok, encoded = cv2.imencode(".jpg", image)
            if not encoded_ok:
                raise RuntimeError("IP camera frame could not be encoded.")
            frame = VisionFrame(
                source_id=self._source.source_id, width=int(width), height=int(height),
                encoding=PixelEncoding.BGR, data=encoded.tobytes(),
                captured_at=datetime.now(timezone.utc),
            )
            return {
                "frame": frame.model_dump(mode="json", exclude={"data"}),
                "jpeg_base64": base64.b64encode(frame.data).decode("ascii"),
            }

    def stop(self) -> dict:
        with self._lock:
            if self._source is not None:
                self._source = self._source.model_copy(update={"state": VisionSourceState.STOPPING})
            capture, self._capture = self._capture, None
            if capture is not None:
                capture.release()
            self._uri = None
            self._source = self._source.model_copy(update={"state": VisionSourceState.DISCONNECTED}) if self._source else None
            self._diagnostics = {"connected": False, "last_error": None}
            return self.status()


ip_camera_manager = IPCameraManager()
