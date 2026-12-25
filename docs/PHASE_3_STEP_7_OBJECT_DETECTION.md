# Phase 3 — Step 7: Local Object Detection Adapter

## Delivered

- Added a lazy ONNX Runtime detector for raw YOLOv5 and YOLOv8 ONNX exports.
- Uses CPUExecutionProvider by default; inference is local and does not call a cloud API.
- Supports a custom newline-separated labels file; COCO-80 labels are the default.
- Applies letterbox preprocessing, confidence filtering, class-aware non-maximum suppression and normalized bounding-box conversion.
- Model weights are not downloaded or committed. AURA does not load the model at startup or during a capability/status request.
- Added single-image detection and detector-status endpoints. Continuous camera inference and queue/backpressure behavior belong to Step 8.

## Model setup

Place a compatible raw-output YOLOv5/YOLOv8 ONNX model in the configured model directory, or use an absolute path. For example:

~~~text
models/vision/yolov8n.onnx
~~~

Set these values in the repository-root `.env`:

~~~dotenv
AURA_VISION_DETECTOR_MODEL=./models/vision/yolov8n.onnx
AURA_VISION_DETECTOR_LABELS=
AURA_VISION_DETECTOR_INPUT_SIZE=640
AURA_VISION_DETECTOR_CONFIDENCE=0.25
AURA_VISION_DETECTOR_IOU=0.45
AURA_VISION_DETECTOR_MAX_DETECTIONS=100
~~~

Install ONNX Runtime if it is not already available:

~~~powershell
python -m pip install onnxruntime
~~~

For CPU-only systems, use a small model such as a nano variant and keep the input size at 640 or lower. Obtain model files from a trusted source and check the model's license and export format. AURA expects a raw YOLO output tensor; end-to-end/NMS-included exports and unrelated ONNX architectures are not supported by this adapter.

For custom classes, set `AURA_VISION_DETECTOR_LABELS` to a UTF-8 text file with one class label per line, in the exact order used during training/export.

## API

- `GET /api/vision/detect/status`: configuration and lazy-load status; does not load weights.
- `POST /api/vision/detect/image`: multipart JPEG, PNG or WebP upload; returns a structured observation.

Each detection includes its label, confidence and normalized `xyxy` bounding box. The response includes source ID, model, processing time and image dimensions. Raw image bytes are not returned or persisted.

## Verification

~~~powershell
pytest -q tests/test_object_detection.py tests/test_vision_config.py tests/test_capabilities.py
pytest -q
python -m pip check
~~~

Tests use a deterministic fake ONNX session and do not download weights. A real-model smoke test requires a compatible local ONNX file configured in `.env`.
