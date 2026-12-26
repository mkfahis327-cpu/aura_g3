"""Local, privacy-conscious OpenCV face-location detection; never identifies people."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from backend.app.vision.face_models import FaceDetection, FaceDetectionObservation
from backend.app.vision.models import VisionFrame


class OpenCVFaceDetector:
    """CPU face detector with bundled and OpenCV-provided Haar cascades."""

    MODEL_NAME = "opencv_haar_frontal_profile"
    CASCADE_NAMES = (
        "haarcascade_frontalface_default.xml",
        "haarcascade_frontalface_alt2.xml",
        "haarcascade_profileface.xml",
    )

    def __init__(self):
        self._lock = threading.RLock()
        self._classifiers = []
        self._last_error: str | None = None
        self._searched_paths: list[str] = []

    @staticmethod
    def _cascade_directories(cv2):
        # Prefer AURA's bundled assets: some OpenCV wheels (including certain
        # 5.x builds) expose cv2.data.haarcascades but ship an empty data folder.
        project_root = Path(__file__).resolve().parents[3]
        candidates = [
            project_root / "models" / "vision" / "haarcascades",
            Path(getattr(cv2.data, "haarcascades", "")),
        ]
        import os
        configured = os.getenv("AURA_VISION_FACE_CASCADE_DIR", "").strip()
        if configured:
            candidates.insert(0, Path(configured).expanduser())
        unique = []
        seen = set()
        for candidate in candidates:
            if not str(candidate):
                continue
            resolved = candidate.resolve()
            if resolved not in seen:
                seen.add(resolved)
                unique.append(resolved)
        return unique

    def _load_classifiers(self):
        try:
            import cv2
        except ImportError as exc:
            self._last_error = "Face detection requires opencv-python in the active AURA environment."
            raise RuntimeError(self._last_error) from exc

        classifiers = []
        searched = []
        for directory in self._cascade_directories(cv2):
            searched.append(str(directory))
            for name in self.CASCADE_NAMES:
                path = directory / name
                if not path.is_file():
                    continue
                classifier = cv2.CascadeClassifier(str(path))
                if not classifier.empty():
                    classifiers.append((name, classifier))
            if classifiers:
                break

        self._searched_paths = searched
        if not classifiers:
            self._last_error = (
                "No valid Haar cascade XML files found. Searched: "
                + "; ".join(searched)
                + ". Restore the bundled models/vision/haarcascades files or set "
                  "AURA_VISION_FACE_CASCADE_DIR to a directory containing the XML files."
            )
            raise RuntimeError(self._last_error)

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
                "searched_directories": self._searched_paths,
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
                for _, classifier in self._classifiers:
                    rectangles = classifier.detectMultiScale(
                        enhanced, scaleFactor=1.08, minNeighbors=4, minSize=(24, 24)
                    )
                    for rectangle in rectangles:
                        x, y, box_width, box_height = map(int, rectangle)
                        x1, y1 = max(0, min(width, x)), max(0, min(height, y))
                        x2 = max(0, min(width, x + box_width))
                        y2 = max(0, min(height, y + box_height))
                        if x2 > x1 and y2 > y1:
                            candidates.append((x1, y1, x2 - x1, y2 - y1))

                candidates.sort(key=lambda box: box[2] * box[3], reverse=True)
                selected = []
                for candidate in candidates:
                    if not any(self._iou(candidate, existing) >= 0.35 for existing in selected):
                        selected.append(candidate)

                faces = [
                    FaceDetection(bbox={
                        "x1": x / width, "y1": y / height,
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
