"""Lazy, local ONNX object detection for AURA (YOLOv5/YOLOv8 exports)."""
from __future__ import annotations

import threading
import time
from pathlib import Path

from backend.app.core.config import get_settings
from backend.app.vision.models import (
    BoundingBox,
    ObservationStatus,
    VisionDetection,
    VisionFrame,
    VisionObservation,
)

# COCO-80 labels used by common YOLOv5/YOLOv8 exports. A custom labels file can
# replace this list for models trained on another dataset.
COCO_LABELS = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck",
    "boat", "traffic light", "fire hydrant", "stop sign", "parking meter", "bench",
    "bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra",
    "giraffe", "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee",
    "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove",
    "skateboard", "surfboard", "tennis racket", "bottle", "wine glass", "cup", "fork",
    "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange", "broccoli",
    "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch", "potted plant",
    "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote", "keyboard",
    "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator", "book",
    "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush",
]


def _iou(box, boxes):
    import numpy as np
    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])
    intersection = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)
    area_a = max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])
    area_b = np.maximum(0, boxes[:, 2] - boxes[:, 0]) * np.maximum(0, boxes[:, 3] - boxes[:, 1])
    return intersection / np.maximum(area_a + area_b - intersection, 1e-9)


def _class_aware_nms(boxes, scores, classes,
                     threshold: float, limit: int) -> list[int]:
    import numpy as np
    kept: list[int] = []
    for class_id in np.unique(classes):
        candidates = np.where(classes == class_id)[0]
        candidates = candidates[np.argsort(scores[candidates])[::-1]]
        while candidates.size:
            current = int(candidates[0])
            kept.append(current)
            if len(kept) >= limit or candidates.size == 1:
                break
            overlaps = _iou(boxes[current], boxes[candidates[1:]])
            candidates = candidates[1:][overlaps <= threshold]
        if len(kept) >= limit:
            break
    return sorted(kept, key=lambda idx: float(scores[idx]), reverse=True)[:limit]


class ONNXObjectDetector:
    """Thread-safe lazy ONNX detector. Supports YOLOv5 and YOLOv8 raw exports."""

    def __init__(self):
        self._lock = threading.RLock()
        self._session = None
        self._input_name: str | None = None
        self._input_height = 640
        self._input_width = 640
        self._input_layout = "NCHW"
        self._labels: list[str] = COCO_LABELS
        self._model_path: Path | None = None
        self._last_error: str | None = None

    def status(self) -> dict:
        settings = get_settings()
        path = settings.vision_detector_model_path
        with self._lock:
            return {
                "configured": path is not None,
                "model_path": str(path) if path else None,
                "model_file_present": bool(path and path.is_file()),
                "loaded": self._session is not None,
                "runtime": "onnxruntime",
                "execution_provider": "CPUExecutionProvider",
                "supported_formats": ["yolov5_onnx", "yolov8_onnx"],
                "last_error": self._last_error,
                "confidence_threshold": settings.vision_detector_confidence,
                "iou_threshold": settings.vision_detector_iou,
                "max_detections": settings.vision_detector_max_detections,
            }

    def _load(self):
        settings = get_settings()
        model_path = settings.vision_detector_model_path
        if model_path is None:
            raise RuntimeError(
                "Object detector is not configured. Set AURA_VISION_DETECTOR_MODEL to a compatible YOLO ONNX file."
            )
        if not model_path.is_file():
            raise RuntimeError(f"Configured detector model file does not exist: {model_path}")
        try:
            import onnxruntime as ort
        except ImportError as exc:
            raise RuntimeError(
                "ONNX Runtime is required for local object detection. Install onnxruntime."
            ) from exc

        try:
            session = ort.InferenceSession(
                str(model_path),
                providers=["CPUExecutionProvider"],
            )
            inputs = session.get_inputs()
            if not inputs:
                raise RuntimeError("The ONNX detector has no input tensor.")
            shape = inputs[0].shape
            if len(shape) != 4:
                raise RuntimeError("Expected a four-dimensional YOLO ONNX image input.")
            # ONNX exports may use NCHW ([N,3,H,W]) or NHWC ([N,H,W,3]).
            # Detect the channel axis instead of assuming every export is NCHW.
            if shape[1] == 3:
                input_layout = "NCHW"
                raw_height, raw_width = shape[2], shape[3]
            elif shape[3] == 3:
                input_layout = "NHWC"
                raw_height, raw_width = shape[1], shape[2]
            else:
                raise RuntimeError(
                    f"Unsupported ONNX image input shape {shape}; expected NCHW or NHWC with 3 channels."
                )
            height = raw_height if isinstance(raw_height, int) else settings.vision_detector_input_size
            width = raw_width if isinstance(raw_width, int) else settings.vision_detector_input_size
            if not isinstance(height, int) or not isinstance(width, int) or height <= 0 or width <= 0:
                raise RuntimeError("The ONNX detector input dimensions are invalid.")
            labels = COCO_LABELS
            labels_path = settings.vision_detector_labels_path
            if labels_path:
                if not labels_path.is_file():
                    raise RuntimeError(f"Configured detector labels file does not exist: {labels_path}")
                labels = [line.strip() for line in labels_path.read_text(encoding="utf-8").splitlines() if line.strip()]
                if not labels:
                    raise RuntimeError("The configured detector labels file is empty.")
            self._session = session
            self._input_name = inputs[0].name
            self._input_height = int(height)
            self._input_width = int(width)
            self._input_layout = input_layout
            self._labels = labels
            self._model_path = model_path
            self._last_error = None
        except Exception as exc:
            self._last_error = str(exc)
            raise RuntimeError(f"Could not load the configured ONNX detector: {exc}") from exc

    def _ensure_loaded(self):
        if self._session is None or self._model_path != get_settings().vision_detector_model_path:
            self._session = None
            self._load()

    def detect_frame(self, frame: VisionFrame) -> VisionObservation:
        started = time.perf_counter()
        with self._lock:
            try:
                self._ensure_loaded()
                try:
                    import numpy as np
                except ImportError as exc:
                    raise RuntimeError("NumPy is required for local object detection.") from exc
                try:
                    import cv2
                except ImportError as exc:
                    raise RuntimeError("Install opencv-python to decode and preprocess detector frames.") from exc
                image = cv2.imdecode(np.frombuffer(frame.data, dtype=np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    raise ValueError("The frame does not contain a readable image.")
                height, width = image.shape[:2]
                if height <= 0 or width <= 0:
                    raise ValueError("The frame has invalid dimensions.")

                scale = min(self._input_width / width, self._input_height / height)
                resized_width = max(1, int(round(width * scale)))
                resized_height = max(1, int(round(height * scale)))
                resized = cv2.resize(image, (resized_width, resized_height))
                pad_x = (self._input_width - resized_width) / 2
                pad_y = (self._input_height - resized_height) / 2
                canvas = np.full((self._input_height, self._input_width, 3), 114, dtype=np.uint8)
                left, top = int(round(pad_x - 0.1)), int(round(pad_y - 0.1))
                canvas[top:top + resized_height, left:left + resized_width] = resized
                rgb = canvas[:, :, ::-1].astype(np.float32) / 255.0
                if self._input_layout == "NCHW":
                    tensor = rgb.transpose(2, 0, 1)
                else:
                    tensor = rgb
                tensor = np.expand_dims(tensor, axis=0)
                outputs = self._session.run(None, {self._input_name: tensor})
                if not outputs:
                    raise RuntimeError("The ONNX detector returned no output tensors.")
                rows = np.asarray(outputs[0])
                if rows.ndim == 3:
                    rows = rows[0]
                if rows.ndim != 2:
                    raise RuntimeError(f"Unsupported YOLO output rank: {rows.ndim}.")

                class_count = len(self._labels)
                if rows.shape[0] in (4 + class_count, 5 + class_count) and rows.shape[1] not in (4 + class_count, 5 + class_count):
                    rows = rows.T
                if rows.shape[1] == 4 + class_count:
                    # YOLOv8: [cx, cy, width, height, class scores...]
                    boxes_xywh = rows[:, :4]
                    class_scores = rows[:, 4:]
                    scores = class_scores.max(axis=1)
                    classes = class_scores.argmax(axis=1)
                elif rows.shape[1] == 5 + class_count:
                    # YOLOv5: [cx, cy, width, height, objectness, class scores...]
                    boxes_xywh = rows[:, :4]
                    class_scores = rows[:, 5:] * rows[:, 4:5]
                    scores = class_scores.max(axis=1)
                    classes = class_scores.argmax(axis=1)
                else:
                    raise RuntimeError(
                        "Unsupported YOLO output shape. Export a raw YOLOv5/YOLOv8 ONNX model "
                        "with COCO-80 outputs or provide a matching labels file."
                    )

                settings = get_settings()
                selected = np.where(scores >= settings.vision_detector_confidence)[0]
                detections: list[VisionDetection] = []
                if selected.size:
                    selected_boxes = boxes_xywh[selected].copy()
                    selected_scores = scores[selected].astype(np.float32)
                    selected_classes = classes[selected].astype(np.int32)
                    xyxy = np.empty_like(selected_boxes, dtype=np.float32)
                    xyxy[:, 0] = selected_boxes[:, 0] - selected_boxes[:, 2] / 2
                    xyxy[:, 1] = selected_boxes[:, 1] - selected_boxes[:, 3] / 2
                    xyxy[:, 2] = selected_boxes[:, 0] + selected_boxes[:, 2] / 2
                    xyxy[:, 3] = selected_boxes[:, 1] + selected_boxes[:, 3] / 2
                    xyxy[:, [0, 2]] = (xyxy[:, [0, 2]] - pad_x) / scale
                    xyxy[:, [1, 3]] = (xyxy[:, [1, 3]] - pad_y) / scale
                    xyxy[:, [0, 2]] = np.clip(xyxy[:, [0, 2]], 0, width)
                    xyxy[:, [1, 3]] = np.clip(xyxy[:, [1, 3]], 0, height)
                    keep = _class_aware_nms(
                        xyxy, selected_scores, selected_classes,
                        settings.vision_detector_iou, settings.vision_detector_max_detections,
                    )
                    for idx in keep:
                        x1, y1, x2, y2 = [float(value) for value in xyxy[idx]]
                        if x2 <= x1 or y2 <= y1:
                            continue
                        class_id = int(selected_classes[idx])
                        label = self._labels[class_id] if 0 <= class_id < len(self._labels) else f"class_{class_id}"
                        detections.append(VisionDetection(
                            label=label,
                            confidence=float(selected_scores[idx]),
                            bbox=BoundingBox(
                                x1=x1 / width, y1=y1 / height,
                                x2=x2 / width, y2=y2 / height,
                            ),
                        ))

                return VisionObservation(
                    source_id=frame.source_id,
                    task="object_detection",
                    model=self._model_path.name if self._model_path else "onnx-detector",
                    status=ObservationStatus.COMPLETED,
                    detections=detections,
                    processing_ms=(time.perf_counter() - started) * 1000,
                    image_width=width,
                    image_height=height,
                )
            except (RuntimeError, ValueError) as exc:
                self._last_error = str(exc)
                raise


object_detector = ONNXObjectDetector()
