"""Local OpenCV Haar face detection. This module never identifies people."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from backend.app.vision.face_models import FaceDetection, FaceDetectionObservation
from backend.app.vision.models import VisionFrame


class OpenCVFaceDetector:
    """Lazy CPU face detector using OpenCV's bundled frontal-face cascade."""

    MODEL_NAME = "opencv_haarcascade_frontalface_default"

    def __init__(self):
        self._lock = threading.RLock()
        self._classifier = None
        self._last_error: str | None = None

    def _load_classifier(self):
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("Face detection requires opencv-python. Install it in the AURA environment.") from exc
        cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        classifier = cv2.CascadeClassifier(str(cascade_path))
        if classifier.empty():
            raise RuntimeError("OpenCV could not load its bundled frontal-face cascade.")
        self._classifier = classifier
        self._last_error = None
        return cv2

    def status(self) -> dict:
        try:
            import importlib.util
            available = importlib.util.find_spec("cv2") is not None
        except (ImportError, ValueError):
            available = False
        with self._lock:
            return {
                "available": available,
                "model": self.MODEL_NAME,
                "loaded": self._classifier is not None,
                "runtime": "opencv",
                "execution_provider": "CPU",
                "identity_recognition": "not_implemented",
                "last_error": self._last_error,
            }

    def detect_frame(self, frame: VisionFrame) -> FaceDetectionObservation:
        started = time.perf_counter()
        with self._lock:
            try:
                if self._classifier is None:
                    cv2 = self._load_classifier()
                else:
                    import cv2
                import numpy as np

                image = cv2.imdecode(np.frombuffer(frame.data, dtype=np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    raise ValueError("The frame does not contain a readable image.")
                height, width = image.shape[:2]
                if height <= 0 or width <= 0:
                    raise ValueError("The frame has invalid dimensions.")
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                # Haar cascades return rectangles, not calibrated confidence scores.
                rectangles = self._classifier.detectMultiScale(
                    gray,
                    scaleFactor=1.1,
                    minNeighbors=5,
                    minSize=(30, 30),
                )
                faces = []
                for x, y, box_width, box_height in rectangles:
                    x1 = max(0, min(width, int(x)))
                    y1 = max(0, min(height, int(y)))
                    x2 = max(0, min(width, int(x + box_width)))
                    y2 = max(0, min(height, int(y + box_height)))
                    if x2 <= x1 or y2 <= y1:
                        continue
                    faces.append(FaceDetection(bbox={
                        "x1": x1 / width,
                        "y1": y1 / height,
                        "x2": x2 / width,
                        "y2": y2 / height,
                    }))
                return FaceDetectionObservation(
                    source_id=frame.source_id,
                    model=self.MODEL_NAME,
                    faces=faces,
                    processing_ms=(time.perf_counter() - started) * 1000,
                    image_width=width,
                    image_height=height,
                )
            except (RuntimeError, ValueError):
                raise
            except Exception as exc:
                self._last_error = str(exc)
                raise RuntimeError(f"Local face detection failed: {type(exc).__name__}: {exc}") from exc


face_detector = OpenCVFaceDetector()
