"""Local, privacy-conscious face detection; detects locations but never identities."""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from backend.app.vision.face_models import FaceDetection, FaceDetectionObservation
from backend.app.vision.models import VisionFrame


class OpenCVFaceDetector:
    """CPU face detector using YuNet on OpenCV 5 and Haar as a legacy fallback."""

    MODEL_NAME = "opencv_yunet_2026may"
    YUNET_FILENAME = "face_detection_yunet_2026may.onnx"
    CASCADE_NAMES = (
        "haarcascade_frontalface_default.xml",
        "haarcascade_frontalface_alt2.xml",
        "haarcascade_profileface.xml",
    )

    def __init__(self):
        self._lock = threading.RLock()
        self._detector = None
        self._classifiers = []
        self._active_model = self.MODEL_NAME
        self._last_error: str | None = None
        self._searched_paths: list[str] = []

    @staticmethod
    def _project_root() -> Path:
        return Path(__file__).resolve().parents[3]

    @classmethod
    def _yunet_paths(cls) -> list[Path]:
        candidates = [cls._project_root() / "models" / "vision" / cls.YUNET_FILENAME]
        configured = os.getenv("AURA_VISION_FACE_MODEL_PATH", "").strip()
        if configured:
            candidates.insert(0, Path(configured).expanduser())
        unique, seen = [], set()
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved not in seen:
                seen.add(resolved)
                unique.append(resolved)
        return unique

    @classmethod
    def _cascade_directories(cls, cv2) -> list[Path]:
        candidates = [cls._project_root() / "models" / "vision" / "haarcascades"]
        data = getattr(cv2, "data", None)
        cascade_dir = getattr(data, "haarcascades", None)
        if cascade_dir:
            candidates.append(Path(cascade_dir))
        configured = os.getenv("AURA_VISION_FACE_CASCADE_DIR", "").strip()
        if configured:
            candidates.insert(0, Path(configured).expanduser())
        unique, seen = [], set()
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved not in seen:
                seen.add(resolved)
                unique.append(resolved)
        return unique

    def _load_detector(self):
        try:
            import cv2
        except ImportError as exc:
            self._last_error = "Face detection requires opencv-python in the active AURA environment."
            raise RuntimeError(self._last_error) from exc

        searched = []
        # OpenCV 5 exposes FaceDetectorYN but may not expose the legacy
        # CascadeClassifier API. Prefer YuNet whenever its model is installed.
        if hasattr(cv2, "FaceDetectorYN") or hasattr(cv2, "FaceDetectorYN_create"):
            for model_path in self._yunet_paths():
                searched.append(str(model_path))
                if not model_path.is_file():
                    continue
                try:
                    create_detector = getattr(getattr(cv2, "FaceDetectorYN", None), "create", None)
                    if create_detector is None:
                        create_detector = getattr(cv2, "FaceDetectorYN_create", None)
                    if create_detector is None:
                        continue
                    detector = create_detector(
                        str(model_path), "", (320, 320), 0.6, 0.3, 5000
                    )
                    if detector is not None:
                        self._detector = detector
                        self._active_model = self.MODEL_NAME
                        self._searched_paths = searched
                        self._last_error = None
                        return cv2, "yunet"
                except Exception as exc:
                    self._last_error = f"Could not initialize YuNet model: {type(exc).__name__}: {exc}"

        if hasattr(cv2, "CascadeClassifier"):
            classifiers = []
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
                    self._classifiers = classifiers
                    self._active_model = "opencv_haar_frontal_profile"
                    self._searched_paths = searched
                    self._last_error = None
                    return cv2, "haar"

        self._searched_paths = searched
        if hasattr(cv2, "FaceDetectorYN"):
            self._last_error = (
                "YuNet face model is missing. Download "
                f"{self.YUNET_FILENAME} into models/vision/ or set "
                "AURA_VISION_FACE_MODEL_PATH to its full path."
            )
        else:
            self._last_error = (
                "This OpenCV build has neither FaceDetectorYN nor CascadeClassifier. "
                "Install a supported opencv-python build."
            )
        raise RuntimeError(self._last_error)

    def status(self) -> dict:
        try:
            import importlib.util
            available = importlib.util.find_spec("cv2") is not None
        except (ImportError, ValueError):
            available = False
        with self._lock:
            return {
                "available": available,
                "model": self._active_model,
                "loaded": self._detector is not None or bool(self._classifiers),
                "loaded_cascades": [name for name, _ in self._classifiers],
                "model_file": self.YUNET_FILENAME,
                "searched_paths": self._searched_paths,
                "runtime": "opencv",
                "execution_provider": "CPU",
                "preprocessing": ["model_native"],
                "identity_recognition": "not_implemented",
                "last_error": self._last_error,
            }

    @staticmethod
    def _iou(a, b) -> float:
        ax, ay, aw, ah = a
        bx, by, bw, bh = b
        x1, y1 = max(ax, bx), max(ay, by)
        x2, y2 = min(ax + aw, bx + bw), min(ay + ah, by + bh)
        intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        union = aw * ah + bw * bh - intersection
        return intersection / union if union > 0 else 0.0

    @classmethod
    def _suppress_duplicates(cls, boxes, threshold: float = 0.35):
        """Merge overlapping detections produced by frontal/profile cascades."""
        ordered = sorted(boxes, key=lambda box: box[2] * box[3], reverse=True)
        selected = []
        for candidate in ordered:
            if not any(cls._iou(candidate, existing) >= threshold for existing in selected):
                selected.append(candidate)
        return selected

    def detect_frame(self, frame: VisionFrame) -> FaceDetectionObservation:
        started = time.perf_counter()
        with self._lock:
            try:
                if self._detector is None and not self._classifiers:
                    cv2, mode = self._load_detector()
                else:
                    import cv2
                    mode = "yunet" if self._detector is not None else "haar"
                import numpy as np

                image = cv2.imdecode(np.frombuffer(frame.data, dtype=np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    raise ValueError("The frame does not contain a readable image.")
                height, width = image.shape[:2]
                if height <= 0 or width <= 0:
                    raise ValueError("The frame has invalid dimensions.")

                candidates = []
                if mode == "yunet":
                    self._detector.setInputSize((width, height))
                    _, detected = self._detector.detect(image)
                    if detected is not None:
                        for row in detected:
                            x, y, box_width, box_height = map(float, row[:4])
                            x1, y1 = max(0.0, min(float(width), x)), max(0.0, min(float(height), y))
                            x2 = max(0.0, min(float(width), x + box_width))
                            y2 = max(0.0, min(float(height), y + box_height))
                            if x2 > x1 and y2 > y1:
                                candidates.append((x1, y1, x2 - x1, y2 - y1))
                else:
                    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                    enhanced = cv2.equalizeHist(gray)
                    for _, classifier in self._classifiers:
                        rectangles = classifier.detectMultiScale(
                            enhanced, scaleFactor=1.08, minNeighbors=4, minSize=(24, 24)
                        )
                        for rectangle in rectangles:
                            x, y, box_width, box_height = map(int, rectangle)
                            x1, y1 = max(0, min(width, x)), max(0, min(height, y))
                            x2, y2 = max(0, min(width, x + box_width)), max(0, min(height, y + box_height))
                            if x2 > x1 and y2 > y1:
                                candidates.append((x1, y1, x2 - x1, y2 - y1))
                    candidates = self._suppress_duplicates(candidates)

                faces = [
                    FaceDetection(bbox={
                        "x1": x / width, "y1": y / height,
                        "x2": (x + box_width) / width,
                        "y2": (y + box_height) / height,
                    })
                    for x, y, box_width, box_height in candidates
                ]
                return FaceDetectionObservation(
                    source_id=frame.source_id,
                    model=self._active_model,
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
