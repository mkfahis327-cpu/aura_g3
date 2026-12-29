"""MediaPipe hand landmarks and conservative static hand-gesture classification.

Frames are decoded in memory only. This detector does not identify people or
store images. It returns 21 landmarks per detected hand and geometry-based labels.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
)
FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")
GESTURE_CLASSES = (
    "open_palm", "fist", "thumbs_up", "thumbs_down", "pointing",
    "victory", "three_fingers", "four_fingers", "ok", "rock_on", "unknown",
)


def _distance(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5


def classify_hand_landmarks(points: list[dict], handedness: str = "Right", world_points: list[dict] | None = None) -> dict:
    """Classify a single 21-point hand using relative landmark geometry."""
    if len(points) != 21:
        raise ValueError("A hand must contain exactly 21 landmarks.")
    p = [(float(item["x"]), float(item["y"]), float(item.get("z", 0))) for item in points]
    wrist = p[0]
    finger_tips = (4, 8, 12, 16, 20)
    finger_pips = (3, 6, 10, 14, 18)
    finger_mcps = (2, 5, 9, 13, 17)

    # Non-thumb fingers extend when their tip is farther from the wrist than
    # their PIP joint, with a small scale-relative margin.
    palm_scale = max(_distance(p[0], p[9]), 1e-5)
    states = {}
    for name, tip, pip in zip(FINGER_NAMES[1:], finger_tips[1:], finger_pips[1:]):
        states[name] = _distance(p[tip], wrist) > _distance(p[pip], wrist) + palm_scale * 0.08

    # Thumb extension is lateral to the palm; use distance from index MCP
    # rather than image x direction so mirrored cameras remain usable.
    states["thumb"] = _distance(p[4], p[5]) > _distance(p[3], p[5]) + palm_scale * 0.12

    extended = [name for name in FINGER_NAMES if states[name]]
    count = len(extended)
    index, middle, ring, pinky, thumb = (states[n] for n in FINGER_NAMES)
    gesture = "unknown"
    if count == 5:
        gesture = "open_palm"
    elif count == 0:
        gesture = "fist"
    elif thumb and not index and not middle and not ring and not pinky:
        # Landmark y increases downwards; account for a tilted hand by checking
        # thumb tip relative to thumb MCP.
        gesture = "thumbs_up" if p[4][1] < p[2][1] else "thumbs_down"
    elif index and not middle and not ring and not pinky:
        gesture = "pointing"
    elif index and middle and not ring and not pinky:
        gesture = "victory"
    elif index and middle and ring and not pinky:
        gesture = "three_fingers"
    elif index and middle and ring and pinky and not thumb:
        gesture = "four_fingers"
    elif index and pinky and not middle and not ring:
        gesture = "rock_on"
    elif thumb and index and not middle and not ring and not pinky:
        gesture = "ok"

    # Recognize an OK-style pinch when the thumb and index fingertips meet.
    if _distance(p[4], p[8]) < palm_scale * 0.35 and middle and ring and pinky:
        gesture = "ok"

    # Approximate palm normal from world landmarks when available.
    # This is a coarse orientation hint only.
    orient = [(float(item["x"]), float(item["y"]), float(item.get("z", 0)))
              for item in (world_points or points)]
    a = tuple(orient[5][i] - orient[0][i] for i in range(3))
    b = tuple(orient[17][i] - orient[0][i] for i in range(3))
    normal = (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )
    normal_len = sum(v * v for v in normal) ** 0.5
    facing = abs(normal[2]) / normal_len if normal_len > 1e-8 else 0.0
    if facing < 0.35:
        orientation = "side"
    else:
        orientation = "front" if normal[2] < 0 else "back"

    return {
        "gesture": gesture,
        "finger_states": states,
        "extended_fingers": extended,
        "palm_orientation": orientation,
        "palm_orientation_confidence": round(min(1.0, facing), 3),
        "handedness": handedness,
    }


class MediaPipeHandGestureDetector:
    MODEL_NAME = "MediaPipe Hand Landmarker"
    def __init__(self, model_path: str | Path | None = None, max_hands: int = 2,
                 min_detection_confidence: float = 0.5, min_presence_confidence: float = 0.5,
                 min_tracking_confidence: float = 0.5):
        root = Path(__file__).resolve().parents[3]
        configured = model_path or os.getenv("AURA_VISION_HAND_MODEL_PATH")
        self.model_path = Path(configured) if configured else root / "models" / "vision" / "hand_landmarker.task"
        self.max_hands = max_hands
        self.min_detection_confidence = min_detection_confidence
        self.min_presence_confidence = min_presence_confidence
        self.min_tracking_confidence = min_tracking_confidence
        self._landmarker = None
        self._lock = threading.RLock()
        self._last_error = None

    def status(self):
        with self._lock:
            return {
                "available": self.model_path.is_file(),
                "loaded": self._landmarker is not None,
                "model": self.MODEL_NAME,
                "model_file": self.model_path.name,
                "model_path": str(self.model_path),
                "runtime": "mediapipe_tasks",
                "execution_provider": "CPU",
                "max_hands": self.max_hands,
                "landmarks_per_hand": 21,
                "gesture_classes": list(GESTURE_CLASSES),
                "palm_orientation": "coarse_world_landmark_estimate",
                "frame_persisted": False,
                "identity_recognition": "not_implemented",
                "last_error": self._last_error,
            }

    def _ensure_loaded(self):
        if self._landmarker is not None:
            return
        if not self.model_path.is_file():
            raise RuntimeError(
                f"Hand model is missing: {self.model_path}. Follow docs/PHASE_3_STEP_13_HAND_GESTURES.md."
            )
        try:
            import mediapipe as mp
            options = mp.tasks.vision.HandLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(self.model_path)),
                running_mode=mp.tasks.vision.RunningMode.IMAGE,
                num_hands=self.max_hands,
                min_hand_detection_confidence=self.min_detection_confidence,
                min_hand_presence_confidence=self.min_presence_confidence,
                min_tracking_confidence=self.min_tracking_confidence,
            )
            self._landmarker = mp.tasks.vision.HandLandmarker.create_from_options(options)
            self._last_error = None
        except Exception as exc:
            self._last_error = str(exc)
            raise RuntimeError(f"Could not load the MediaPipe hand model: {exc}") from exc

    def detect_frame(self, frame):
        started = time.perf_counter()
        with self._lock:
            try:
                import cv2
                import mediapipe as mp
                import numpy as np
            except ImportError as exc:
                raise RuntimeError("Install mediapipe and opencv-contrib-python to enable hand landmarks.") from exc
            self._ensure_loaded()
            image = cv2.imdecode(np.frombuffer(frame.data, dtype=np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise ValueError("The frame does not contain a readable image.")
            height, width = image.shape[:2]
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = self._landmarker.detect(mp_image)
            hands = []
            for index, landmarks in enumerate(result.hand_landmarks or []):
                world = (result.hand_world_landmarks[index]
                         if result.hand_world_landmarks and index < len(result.hand_world_landmarks) else landmarks)
                categories = (result.handedness[index] if result.handedness and index < len(result.handedness) else [])
                handed = categories[0].category_name if categories else "Unknown"
                score = float(categories[0].score) if categories else 0.0
                normalized = [{"x": round(float(p.x), 6), "y": round(float(p.y), 6), "z": round(float(p.z), 6)}
                              for p in landmarks]
                world_points = [{"x": float(p.x), "y": float(p.y), "z": float(p.z)} for p in world]
                classification = classify_hand_landmarks(normalized, handed, world_points)
                hands.append({
                    "hand_index": index,
                    "handedness": handed,
                    "handedness_confidence": round(score, 4),
                    **classification,
                    "connections": HAND_CONNECTIONS,
                    "landmarks": [
                        {**point, "pixel_x": round(point["x"] * width, 2),
                         "pixel_y": round(point["y"] * height, 2)}
                        for point in normalized
                    ],
                })
            return {
                "status": "completed",
                "model": self.MODEL_NAME,
                "runtime": "mediapipe_tasks",
                "execution_provider": "CPU",
                "width": width,
                "height": height,
                "hand_count": len(hands),
                "hands": hands,
                "processing_ms": round((time.perf_counter() - started) * 1000, 2),
                "source_id": getattr(frame, "source_id", "camera-session"),
                "frame_persisted": False,
            }


hand_gesture_detector = MediaPipeHandGestureDetector()
