"""Local, privacy-conscious OpenCV face-location detection; never identifies people."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from backend.app.vision.face_models import FaceDetection, FaceDetectionObservation
from backend.app.vision.models import VisionFrame


class OpenCVFaceDetector:
    """CPU face detector with histogram equalization and frontal/profile cascades."""

    MODEL_NAME = "opencv_haar_frontal_profile"

    def __init__(self):
        self._lock = threading.RLock()
        self._classifiers = []
        self._last_error: str | None = None

    def _load_classifiers(self):
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("Face detection requires opencv-python. Install it in the AURA environment.") from exc

        cascade_dir = Path(cv2.data.haarcascades)
        cascade_names = (
            "haarcascade_frontalface_default.xml",
            "haarcascade_frontalface_alt2.xml",
            "haarcascade_profileface.xml",
        )
        classifiers = []
        for name in cascade_names:
            path = cascade_dir / name
            if not path.is_file():
                continue
            classifier = cv2.CascadeClassifier(str(path))
            if not classifier.empty():
                classifiers.append((name, classifier))
        if not classifiers:
            raise RuntimeError("OpenCV could not load any frontal or profile face cascade files.")
        self._classifiers = classifiers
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
                "loaded": bool(self._classifiers),
                "loaded_cascades": [name for name, _ in self._classifiers],
                "runtime": "opencv",
                "execution_provider": "CPU",
                "preprocessing": ["grayscale", "histogram_equalization"],
                "identity_recognition": "not_implemented",
                "last_error": self._last_error,
            }

    @staticmethod
    def _iou(a, b):
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        x1, y1 = max(ax, bx), max(ay, by)
        x2, y2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
        intersection = max(0, x2 - x1) * max(0, y2 - y1)
        union = aw * ah + bw * bh - intersection
        return intersection / union if union else 0.0

    def detect_frame(self, frame: VisionFrame) -> FaceDetectionObservation:
        started = time.perf_counter()
        with self._lock:
            try:
                if not self._classifiers:
                    cv2 = self._load_classifiers()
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
                enhanced = cv2.equalizeHist(gray)
                candidates = []
                for cascade_name, classifier in self._classifiers:
                    # Slightly more permissive than the original single-cascade pass.
                    rectangles = classifier.detectMultiScale(
                        enhanced,
                        scaleFactor=1.08,
                        minNeighbors=4,
                        minSize=(24, 24),
                    )
                    for rectangle in rectangles:
                        x, y, box_width, box_height = map(int, rectangle)
                        x1 = max(0, min(width, x))
                        y1 = max(0, min(height, y))
                        x2 = max(0, min(width, x + box_width))
                        y2 = max(0, min(height, y + box_height))
                        if x2 > x1 and y2 > y1:
                            candidates.append((x1, y1, x2 - x1, y2 - y1))

                # Merge overlapping results from the different cascades.
                candidates.sort(key=lambda box: box[2] * box[3], reverse=True)
                selected = []
                for candidate in candidates:
                    if not any(self._iou(candidate, existing) >= 0.35 for existing in selected):
                        selected.append(candidate)

                faces = [
                    FaceDetection(bbox={
                        "x1": x / width,
                        "y1": y / height,
                        "x2": (x + box_width) / width,
                        "y2": (y + box_height) / height,
                    })
                    for x, y, box_width, box_height in selected
                ]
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
