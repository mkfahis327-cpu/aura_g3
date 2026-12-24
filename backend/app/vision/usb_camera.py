"""Explicitly managed USB webcam source for AURA (no import-time device access)."""
from __future__ import annotations

import base64
import threading
from datetime import datetime, timezone

from backend.app.core.config import get_settings
from backend.app.vision.models import PixelEncoding, VisionFrame, VisionSource, VisionSourceState, VisionSourceType


class USBCameraManager:
    def __init__(self):
        self._lock = threading.RLock()
        self._capture = None
        self._source: VisionSource | None = None

    def status(self) -> dict:
        with self._lock:
            return self._source.model_dump(mode="json") if self._source else {
                "source_id": "usb-camera", "source_type": "usb_camera",
                "state": "disconnected", "camera_index": None,
            }

    def start(self, camera_index: int = 0) -> dict:
        if camera_index < 0:
            raise ValueError("camera_index must be zero or greater.")
        with self._lock:
            if self._capture is not None:
                if self._source and self._source.camera_index == camera_index:
                    return self.status()
                self.stop()
            source = VisionSource(
                source_id=f"usb-camera-{camera_index}",
                source_type=VisionSourceType.USB_CAMERA,
                state=VisionSourceState.CONNECTING,
                camera_index=camera_index,
                label=f"USB Camera {camera_index}",
            )
            self._source = source
            try:
                import cv2
                settings = get_settings()
                capture = cv2.VideoCapture(camera_index)
                if not capture.isOpened():
                    capture.release()
                    self._source = source.model_copy(update={"state": VisionSourceState.ERROR})
                    raise RuntimeError(f"USB camera {camera_index} could not be opened.")
                capture.set(cv2.CAP_PROP_FRAME_WIDTH, settings.vision_capture_width)
                capture.set(cv2.CAP_PROP_FRAME_HEIGHT, settings.vision_capture_height)
                capture.set(cv2.CAP_PROP_FPS, settings.vision_target_fps)
                ok, frame = capture.read()
                if not ok or frame is None:
                    capture.release()
                    self._source = source.model_copy(update={"state": VisionSourceState.ERROR})
                    raise RuntimeError(f"USB camera {camera_index} opened but returned no frame.")
                self._capture = capture
                self._source = source.model_copy(update={"state": VisionSourceState.STREAMING})
                return self.status()
            except ImportError as exc:
                self._source = source.model_copy(update={"state": VisionSourceState.ERROR})
                raise RuntimeError("Install opencv-python to use a USB webcam.") from exc

    def read_frame(self) -> dict:
        with self._lock:
            if self._capture is None or self._source is None:
                raise RuntimeError("No USB camera is running. Start a camera first.")
            ok, image = self._capture.read()
            if not ok or image is None:
                raise RuntimeError("USB camera frame capture failed.")
            import cv2
            height, width = image.shape[:2]
            encoded_ok, encoded = cv2.imencode(".jpg", image)
            if not encoded_ok:
                raise RuntimeError("USB camera frame could not be encoded.")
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
            if self._source is not None:
                self._source = self._source.model_copy(update={"state": VisionSourceState.DISCONNECTED})
            return self.status()


usb_camera_manager = USBCameraManager()
