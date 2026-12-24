# Phase 3 — Step 2: Vision Data Models

Implemented in `backend/app/vision/models.py`.

## Contracts

- `VisionSource`: source type, stable ID, lifecycle state and validated camera locator. USB sources require a non-negative camera index; IP/Android sources require a URI. Constructing a model never opens a camera.
- `VisionFrame`: frame ID, source, UTC capture timestamp, dimensions and pixel encoding. Raw pixel bytes are excluded from model serialization and representations.
- `BoundingBox`: normalized `xyxy` coordinates with bounds and positive-area validation.
- `VisionDetection`: label, confidence, bounding box, optional track ID and attributes.
- `VisionObservation`: source/time/task/model, status, detections, processing duration and image dimensions. Failed results require an error message.

The models use Pydantic validation and do not add a camera or inference dependency.

## Tests

Run:

```powershell
pytest -q tests/test_vision_models.py
pytest -q
```

The tests cover source locator requirements, bounding-box bounds/order, hidden frame payloads, confidence validation, failed-observation details and structured detections.
