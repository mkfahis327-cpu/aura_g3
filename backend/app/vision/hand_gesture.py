"""MediaPipe Gesture Recognizer with hand landmarks and conservative fallbacks.

Frames are decoded in memory only. No identity recognition or image persistence.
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
    "victory", "i_love_you", "three_fingers", "four_fingers", "ok",
    "rock_on", "unknown",
)
MODEL_GESTURES = {
    "Open_Palm": "open_palm",
    "Closed_Fist": "fist",
    "Thumb_Up": "thumbs_up",
    "Thumb_Down": "thumbs_down",
    "Pointing_Up": "pointing",
    "Victory": "victory",
    "ILoveYou": "i_love_you",
}


def _distance(a, b):
    return sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5


def _angle(a, b, c):
    """Return the 3-D angle ABC in degrees."""
    ba = tuple(a[i] - b[i] for i in range(3))
    bc = tuple(c[i] - b[i] for i in range(3))
    la = sum(v * v for v in ba) ** 0.5
    lb = sum(v * v for v in bc) ** 0.5
    if la < 1e-8 or lb < 1e-8:
        return 0.0
    cosine = sum(ba[i] * bc[i] for i in range(3)) / (la * lb)
    import math
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def classify_hand_landmarks(points: list[dict], handedness: str = "Right",
                            world_points: list[dict] | None = None) -> dict:
    """Rotation-tolerant geometric fallback using 3-D joint angles."""
    if len(points) != 21:
        raise ValueError("A hand must contain exactly 21 landmarks.")
    source = world_points if world_points and len(world_points) == 21 else points
    p = [(float(item["x"]), float(item["y"]), float(item.get("z", 0))) for item in source]
    # Landmark indices: MCP=(5,9,13,17), PIP=(6,10,14,18), DIP=(7,11,15,19), tips=(8,12,16,20).
    finger_indices = {
        "index": (5, 6, 7, 8),
        "middle": (9, 10, 11, 12),
        "ring": (13, 14, 15, 16),
        "pinky": (17, 18, 19, 20),
    }
    palm_scale = max(_distance(p[0], p[9]), 1e-6)
    states = {}
    for name, (mcp, pip, dip, tip) in finger_indices.items():
        mcp_angle = _angle(p[0], p[mcp], p[pip])
        pip_angle = _angle(p[mcp], p[pip], p[dip])
        tip_reach = _distance(p[mcp], p[tip]) / palm_scale
        states[name] = mcp_angle >= 125 and pip_angle >= 150 and tip_reach >= 0.55

    # Thumb extension uses both joint straightness and separation from the palm.
    thumb_mcp_angle = _angle(p[1], p[2], p[3])
    thumb_ip_angle = _angle(p[2], p[3], p[4])
    thumb_separation = _distance(p[4], p[5]) / palm_scale
    states["thumb"] = thumb_mcp_angle >= 115 and thumb_ip_angle >= 145 and thumb_separation >= 0.32

    index, middle, ring, pinky, thumb = (states[n] for n in FINGER_NAMES)
    extended = [name for name in FINGER_NAMES if states[name]]
    gesture = "unknown"

    # Pinch detection is evaluated before finger-count patterns.
    pinch = _distance(p[4], p[8]) / palm_scale < 0.28
    if pinch and middle and ring and pinky:
        gesture = "ok"
    elif all(states.values()):
        gesture = "open_palm"
    elif not any(states.values()):
        gesture = "fist"
    elif thumb and not index and not middle and not ring and not pinky:
        # Rotation-invariant thumb direction relative to the wrist-to-middle-MCP axis.
        axis = tuple(p[9][i] - p[0][i] for i in range(3))
        thumb_vec = tuple(p[4][i] - p[2][i] for i in range(3))
        dot = sum(axis[i] * thumb_vec[i] for i in range(3))
        gesture = "thumbs_up" if dot >= 0 else "thumbs_down"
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

    # Estimate palm normal in hand-local 3-D coordinates; orientation is advisory.
    a = tuple(p[5][i] - p[0][i] for i in range(3))
    b = tuple(p[17][i] - p[0][i] for i in range(3))
    normal = (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )
    normal_len = sum(v * v for v in normal) ** 0.5
    facing = abs(normal[2]) / normal_len if normal_len > 1e-8 else 0.0
    orientation = "side" if facing < 0.35 else ("front" if normal[2] < 0 else "back")
    return {
        "gesture": gesture,
        "gesture_confidence": 0.0 if gesture == "unknown" else 0.55,
        "gesture_source": "geometry_fallback",
        "finger_states": states,
        "extended_fingers": extended,
        "palm_orientation": orientation,
        "palm_orientation_confidence": round(min(1.0, facing), 3),
        "handedness": handedness,
    }


class MediaPipeHandGestureDetector:
    MODEL_NAME = "MediaPipe Gesture Recognizer"
    def __init__(self, model_path: str | Path | None = None, max_hands: int = 2,
                 min_detection_confidence: float = 0.55, min_presence_confidence: float = 0.55,
                 min_tracking_confidence: float = 0.55, min_gesture_confidence: float = 0.55):
        root = Path(__file__).resolve().parents[3]
        configured = model_path or os.getenv("AURA_VISION_GESTURE_MODEL_PATH")
        self.model_path = Path(configured) if configured else root / "models" / "vision" / "gesture_recognizer.task"
        self.max_hands = max_hands
        self.min_detection_confidence = min_detection_confidence
        self.min_presence_confidence = min_presence_confidence
        self.min_tracking_confidence = min_tracking_confidence
        self.min_gesture_confidence = min_gesture_confidence
        self._recognizer = None
        self._lock = threading.RLock()
        self._last_error = None

    def status(self):
        with self._lock:
            return {
                "available": self.model_path.is_file(),
                "loaded": self._recognizer is not None,
                "model": self.MODEL_NAME,
                "model_file": self.model_path.name,
                "model_path": str(self.model_path),
                "runtime": "mediapipe_tasks_gesture_recognizer",
                "execution_provider": "CPU",
                "max_hands": self.max_hands,
                "landmarks_per_hand": 21,
                "gesture_classes": list(GESTURE_CLASSES),
                "classifier": "pretrained_mediapipe_gesture_classifier_with_3d_fallback",
                "frame_persisted": False,
                "identity_recognition": "not_implemented",
                "last_error": self._last_error,
            }

    def _ensure_loaded(self):
        if self._recognizer is not None:
            return
        if not self.model_path.is_file():
            raise RuntimeError(
                f"Gesture model is missing: {self.model_path}. Download gesture_recognizer.task "
                "using docs/PHASE_3_STEP_13_HAND_GESTURES.md."
            )
        try:
            import mediapipe as mp
            options = mp.tasks.vision.GestureRecognizerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(self.model_path)),
                running_mode=mp.tasks.vision.RunningMode.IMAGE,
                num_hands=self.max_hands,
                min_hand_detection_confidence=self.min_detection_confidence,
                min_hand_presence_confidence=self.min_presence_confidence,
                min_tracking_confidence=self.min_tracking_confidence,
            )
            self._recognizer = mp.tasks.vision.GestureRecognizer.create_from_options(options)
            self._last_error = None
        except Exception as exc:
            self._last_error = str(exc)
            raise RuntimeError(f"Could not load the MediaPipe Gesture Recognizer: {exc}") from exc

    def detect_frame(self, frame):
        started = time.perf_counter()
        with self._lock:
            try:
                import cv2
                import mediapipe as mp
                import numpy as np
            except ImportError as exc:
                raise RuntimeError("Install mediapipe and opencv-contrib-python to enable hand gestures.") from exc
            self._ensure_loaded()
            image = cv2.imdecode(np.frombuffer(frame.data, dtype=np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise ValueError("The frame does not contain a readable image.")
            height, width = image.shape[:2]
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = self._recognizer.recognize(mp_image)
            hands = []
            for index, landmarks in enumerate(result.hand_landmarks or []):
                world = (result.hand_world_landmarks[index]
                         if result.hand_world_landmarks and index < len(result.hand_world_landmarks) else landmarks)
                categories = result.handedness[index] if result.handedness and index < len(result.handedness) else []
                handed = categories[0].category_name if categories else "Unknown"
                handed_score = float(categories[0].score) if categories else 0.0
                normalized = [{"x": round(float(p.x), 6), "y": round(float(p.y), 6), "z": round(float(p.z), 6)}
                              for p in landmarks]
                world_points = [{"x": float(p.x), "y": float(p.y), "z": float(p.z)} for p in world]
                classification = classify_hand_landmarks(normalized, handed, world_points)

                model_categories = result.gestures[index] if result.gestures and index < len(result.gestures) else []
                best = model_categories[0] if model_categories else None
                model_name = getattr(best, "category_name", "None") if best else "None"
                model_score = float(getattr(best, "score", 0.0)) if best else 0.0
                mapped = MODEL_GESTURES.get(model_name)
                if mapped and model_score >= self.min_gesture_confidence:
                    classification.update({
                        "gesture": mapped,
                        "gesture_confidence": round(model_score, 4),
                        "gesture_source": "mediapipe_pretrained",
                    })
                else:
                    classification["gesture_confidence"] = round(
                        max(0.0, min(0.54, classification["gesture_confidence"])), 4
                    )
                hands.append({
                    "hand_index": index,
                    "handedness": handed,
                    "handedness_confidence": round(handed_score, 4),
                    "model_gesture": model_name,
                    "model_gesture_confidence": round(model_score, 4),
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
                "runtime": "mediapipe_tasks_gesture_recognizer",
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
