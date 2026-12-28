"""OpenCV DNN human pose estimation and rule-based body gesture recognition.

The detector consumes a YOLOv8-pose ONNX export and returns normalized COCO-17
keypoints. Posture labels are derived from visible landmarks; this module does
not claim to recognize motion-based gestures or identify people.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

POSE_KEYPOINTS = (
    "nose", "left_eye", "right_eye", "left_ear", "right_ear",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_hip", "right_hip",
    "left_knee", "right_knee", "left_ankle", "right_ankle",
)

POSE_SKELETON = (
    (5, 6), (5, 7), (7, 9), (6, 8), (8, 10),
    (5, 11), (6, 12), (11, 12), (11, 13), (13, 15),
    (12, 14), (14, 16), (0, 1), (0, 2), (1, 3), (2, 4),
)

GESTURE_CLASSES = [
    "arms_raised", "left_arm_raised", "right_arm_raised",
    "t_pose", "left_arm_extended", "right_arm_extended",
    "hands_on_hips", "hands_on_head", "arms_crossed",
    "hands_clasped", "leaning_left", "leaning_right",
    "standing", "sitting", "squat", "unknown",
]


def classify_body_gestures(keypoints: list[dict], visibility_threshold: float = 0.35) -> list[str]:
    """Classify visible static body postures from normalized COCO-17 landmarks.

    Coordinates are normalized to [0, 1], with y increasing downwards. Labels
    are deliberately conservative and mutually exclusive to avoid stacking
    contradictory postures. Dynamic actions such as waving need temporal data.
    """
    points = {item.get("name"): item for item in keypoints}

    def point(name: str):
        item = points.get(name)
        if not item:
            return None
        try:
            x, y = float(item["x"]), float(item["y"])
            visibility = float(item.get("visibility", 0))
        except (KeyError, TypeError, ValueError):
            return None
        if visibility < visibility_threshold or not (0 <= x <= 1 and 0 <= y <= 1):
            return None
        return (x, y)

    names = (
        "left_shoulder", "right_shoulder", "left_wrist", "right_wrist",
    )
    required = [point(name) for name in names]
    if any(value is None for value in required):
        return ["unknown"]

    ls, rs, lw, rw = required
    shoulder_y = (ls[1] + rs[1]) / 2
    shoulder_x = (ls[0] + rs[0]) / 2
    shoulder_span = max(abs(ls[0] - rs[0]), 0.04)
    wrist_y = (lw[1] + rw[1]) / 2

    left_up = lw[1] < ls[1] - 0.08
    right_up = rw[1] < rs[1] - 0.08
    if left_up and right_up:
        return ["arms_raised"]
    if left_up:
        return ["left_arm_raised"]
    if right_up:
        return ["right_arm_raised"]

    level = abs(lw[1] - rw[1]) <= 0.12
    left_extended = lw[0] < ls[0] - shoulder_span * 0.45 and abs(lw[1] - ls[1]) <= 0.16
    right_extended = rw[0] > rs[0] + shoulder_span * 0.45 and abs(rw[1] - rs[1]) <= 0.16
    if level and left_extended and right_extended and abs(wrist_y - shoulder_y) <= 0.16:
        return ["t_pose"]

    left_hip, right_hip = point("left_hip"), point("right_hip")
    if left_hip and right_hip:
        hip_mid_y = (left_hip[1] + right_hip[1]) / 2
        chest_y = (shoulder_y + hip_mid_y) / 2

        # Check chest-level hand configurations before the broader hip rule.
        chest_band = abs(lw[1] - chest_y) < 0.18 and abs(rw[1] - chest_y) < 0.18
        crossed = lw[0] > shoulder_x + 0.015 and rw[0] < shoulder_x - 0.015
        if chest_band and crossed:
            return ["arms_crossed"]

        clasped = (
            abs(lw[0] - rw[0]) < shoulder_span * 0.55
            and abs(lw[1] - rw[1]) < 0.12
            and chest_band
        )
        if clasped:
            return ["hands_clasped"]

        near_left_hip = (
            abs(lw[0] - left_hip[0]) < shoulder_span * 0.55
            and abs(lw[1] - left_hip[1]) < 0.14
        )
        near_right_hip = (
            abs(rw[0] - right_hip[0]) < shoulder_span * 0.55
            and abs(rw[1] - right_hip[1]) < 0.14
        )
        if near_left_hip and near_right_hip:
            return ["hands_on_hips"]

        nose = point("nose")
        if nose and lw[1] < shoulder_y and rw[1] < shoulder_y:
            if abs(lw[0] - nose[0]) < shoulder_span * 1.1 and abs(rw[0] - nose[0]) < shoulder_span * 1.1:
                return ["hands_on_head"]

        hip_mid_x = (left_hip[0] + right_hip[0]) / 2
        shift = shoulder_x - hip_mid_x
        if shift > shoulder_span * 0.55:
            return ["leaning_right"]
        if shift < -shoulder_span * 0.55:
            return ["leaning_left"]

    if left_extended:
        return ["left_arm_extended"]
    if right_extended:
        return ["right_arm_extended"]

    left_knee, right_knee = point("left_knee"), point("right_knee")
    left_ankle, right_ankle = point("left_ankle"), point("right_ankle")
    if left_hip and right_hip and left_knee and right_knee:
        hip_y = (left_hip[1] + right_hip[1]) / 2
        knee_y = (left_knee[1] + right_knee[1]) / 2
        ankles_visible = left_ankle is not None and right_ankle is not None
        if ankles_visible and hip_y > knee_y + 0.06:
            return ["squat"]
        if not ankles_visible and hip_y > knee_y - 0.04:
            return ["sitting"]
        if ankles_visible and hip_y < knee_y - 0.08:
            return ["standing"]

    return ["unknown"]


class OpenCVPoseGestureDetector:
    """Lazy OpenCV DNN inference for YOLOv8-pose ONNX models on CPU."""

    INPUT_WIDTH = 640
    INPUT_HEIGHT = 480
    MODEL_NAME = "yolov8n-pose"

    def __init__(self, model_path: str | Path | None = None, confidence: float = 0.35, keypoint_confidence: float = 0.35, max_people: int = 10):
        root = Path(__file__).resolve().parents[3]
        configured = model_path or os.getenv("AURA_VISION_POSE_MODEL_PATH")
        self.model_path = Path(configured) if configured else root / "models" / "vision" / "yolov8n-pose.onnx"
        self.confidence = confidence
        self.keypoint_confidence = keypoint_confidence
        self.max_people = max_people
        self._net = None
        self._lock = threading.RLock()
        self._last_error: str | None = None

    def status(self) -> dict:
        with self._lock:
            return {
                "available": self.model_path.is_file(),
                "loaded": self._net is not None,
                "model": self.MODEL_NAME,
                "model_file": self.model_path.name,
                "model_path": str(self.model_path),
                "runtime": "opencv_dnn",
                "execution_provider": "CPU",
                "keypoints": len(POSE_KEYPOINTS),
                "gesture_classes": GESTURE_CLASSES,
                "frame_persisted": False,
                "identity_recognition": "not_implemented",
                "last_error": self._last_error,
            }

    def _ensure_loaded(self):
        if self._net is not None:
            return
        if not self.model_path.is_file():
            raise RuntimeError(
                f"Pose model is missing: {self.model_path}. Follow docs/PHASE_3_STEP_13_POSE_GESTURE.md."
            )
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("Install opencv-python to enable pose estimation.") from exc
        try:
            net = cv2.dnn.readNetFromONNX(str(self.model_path))
            net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
            net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
            self._net = net
            self._last_error = None
        except Exception as exc:
            self._last_error = str(exc)
            raise RuntimeError(f"Could not load the YOLOv8-pose ONNX model: {exc}") from exc

    @staticmethod
    def _rows(output):
        import numpy as np
        rows = np.asarray(output)
        if rows.ndim == 3:
            rows = rows[0]
        if rows.ndim != 2:
            raise RuntimeError(f"Unsupported pose output shape: {rows.shape}")
        if rows.shape[0] in (56, 57) and rows.shape[1] > rows.shape[0]:
            rows = rows.T
        if rows.shape[1] not in (56, 57):
            raise RuntimeError(
                f"Expected YOLOv8-pose output with 56 or 57 values per candidate, got {rows.shape}."
            )
        return rows

    def detect_frame(self, frame) -> dict:
        started = time.perf_counter()
        with self._lock:
            try:
                try:
                    import cv2
                    import numpy as np
                except ImportError as exc:
                    raise RuntimeError("Install opencv-python and numpy to enable pose estimation.") from exc
                self._ensure_loaded()
                image = cv2.imdecode(np.frombuffer(frame.data, dtype=np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    raise ValueError("The frame does not contain a readable image.")
                height, width = image.shape[:2]
                scale = min(self.INPUT_WIDTH / width, self.INPUT_HEIGHT / height)
                resized_w, resized_h = max(1, round(width * scale)), max(1, round(height * scale))
                resized = cv2.resize(image, (resized_w, resized_h))
                pad_x, pad_y = (self.INPUT_WIDTH - resized_w) / 2, (self.INPUT_HEIGHT - resized_h) / 2
                canvas = np.full((self.INPUT_HEIGHT, self.INPUT_WIDTH, 3), 114, dtype=np.uint8)
                left, top = round(pad_x), round(pad_y)
                canvas[top:top + resized_h, left:left + resized_w] = resized
                blob = cv2.dnn.blobFromImage(canvas, 1 / 255.0, (self.INPUT_WIDTH, self.INPUT_HEIGHT), swapRB=True, crop=False)
                self._net.setInput(blob)
                raw = self._net.forward()
                rows = self._rows(raw)

                boxes, scores, candidates = [], [], []
                for row in rows:
                    score = float(row[4])
                    if score < self.confidence:
                        continue
                    cx, cy, box_w, box_h = [float(value) for value in row[:4]]
                    x1 = max(0.0, min(float(width), (cx - box_w / 2 - pad_x) / scale))
                    y1 = max(0.0, min(float(height), (cy - box_h / 2 - pad_y) / scale))
                    x2 = max(0.0, min(float(width), (cx + box_w / 2 - pad_x) / scale))
                    y2 = max(0.0, min(float(height), (cy + box_h / 2 - pad_y) / scale))
                    if x2 <= x1 or y2 <= y1:
                        continue
                    keypoints = []
                    values = row[5:56].reshape(17, 3)
                    for name, (kx, ky, visibility) in zip(POSE_KEYPOINTS, values):
                        px = max(0.0, min(1.0, (float(kx) - pad_x) / scale / width))
                        py = max(0.0, min(1.0, (float(ky) - pad_y) / scale / height))
                        keypoints.append({
                            "name": name, "x": round(px, 6), "y": round(py, 6),
                            "visibility": round(float(max(0.0, min(1.0, visibility))), 4),
                        })
                    boxes.append([x1, y1, x2 - x1, y2 - y1])
                    scores.append(score)
                    candidates.append({
                        "bbox": {"x1": round(x1 / width, 6), "y1": round(y1 / height, 6),
                                 "x2": round(x2 / width, 6), "y2": round(y2 / height, 6)},
                        "confidence": round(score, 4),
                        "keypoints": keypoints,
                        "gestures": classify_body_gestures(keypoints, self.keypoint_confidence),
                    })

                indices = cv2.dnn.NMSBoxes(boxes, scores, self.confidence, 0.45)
                selected = np.asarray(indices).reshape(-1).tolist() if len(indices) else []
                people = [candidates[index] for index in selected[:self.max_people]]
                return {
                    "source_id": frame.source_id,
                    "task": "pose_gesture",
                    "model": self.model_path.name,
                    "status": "completed",
                    "people": people,
                    "person_count": len(people),
                    "skeleton": [[POSE_KEYPOINTS[a], POSE_KEYPOINTS[b]] for a, b in POSE_SKELETON],
                    "processing_ms": round((time.perf_counter() - started) * 1000, 2),
                    "image_width": width,
                    "image_height": height,
                    "frame_persisted": False,
                }
            except (RuntimeError, ValueError) as exc:
                self._last_error = str(exc)
                raise


pose_gesture_detector = OpenCVPoseGestureDetector()
