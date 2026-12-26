"""OpenCV DNN human pose estimation and rule-based body gesture recognition.

The detector consumes a YOLOv8-pose ONNX export and returns normalized COCO-17
keypoints. It never stores frames or attempts to identify a person.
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

def classify_body_gestures(keypoints: list[dict], visibility_threshold: float = 0.35) -> list[str]:
    """Classify conservative two-arm postures from COCO-17 normalized points."""
    points = {item.get("name"): item for item in keypoints}
    required = ("left_shoulder", "right_shoulder", "left_wrist", "right_wrist")
    if any(name not in points or float(points[name].get("visibility", 0)) < visibility_threshold for name in required):
        return ["unknown"]

    ls, rs = points["left_shoulder"], points["right_shoulder"]
    lw, rw = points["left_wrist"], points["right_wrist"]
    shoulder_y = (float(ls["y"]) + float(rs["y"])) / 2
    wrist_y = (float(lw["y"]) + float(rw["y"])) / 2
    shoulder_span = max(abs(float(ls["x"]) - float(rs["x"])), 0.04)

    if float(lw["y"]) < float(ls["y"]) - 0.08 and float(rw["y"]) < float(rs["y"]) - 0.08:
        return ["arms_raised"]

    level = abs(float(lw["y"]) - float(rw["y"])) <= 0.12
    extended = (
        float(lw["x"]) < float(ls["x"]) - shoulder_span * 0.45
        and float(rw["x"]) > float(rs["x"]) + shoulder_span * 0.45
    )
    if level and extended and abs(wrist_y - shoulder_y) <= 0.16:
        return ["t_pose"]

    hips = (points.get("left_hip"), points.get("right_hip"))
    if all(hip and float(hip.get("visibility", 0)) >= visibility_threshold for hip in hips):
        near_left = abs(float(lw["x"]) - float(hips[0]["x"])) < shoulder_span * 0.9 and abs(float(lw["y"]) - float(hips[0]["y"])) < 0.22
        near_right = abs(float(rw["x"]) - float(hips[1]["x"])) < shoulder_span * 0.9 and abs(float(rw["y"]) - float(hips[1]["y"])) < 0.22
        if near_left and near_right:
            return ["hands_on_hips"]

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
                "gesture_classes": ["arms_raised", "t_pose", "hands_on_hips", "unknown"],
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
