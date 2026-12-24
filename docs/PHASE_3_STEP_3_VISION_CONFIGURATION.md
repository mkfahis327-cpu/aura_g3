# Phase 3 — Step 3: Vision Configuration and Runtime Capabilities

## Configuration

Vision settings live in `backend/app/core/config.py` and use the repository's existing `AURA_` environment prefix.

| Setting | Default | Purpose |
|---|---:|---|
| `AURA_VISION_CAPTURE_WIDTH` | 640 | Requested capture width |
| `AURA_VISION_CAPTURE_HEIGHT` | 480 | Requested capture height |
| `AURA_VISION_TARGET_FPS` | 15 | Capture target |
| `AURA_VISION_INFERENCE_INTERVAL_MS` | 200 | Minimum inference interval |
| `AURA_VISION_MAX_QUEUE_SIZE` | 2 | Bounded frame queue capacity |
| `AURA_VISION_MAX_UPLOAD_BYTES` | 10485760 | Maximum upload size (10 MiB) |
| `AURA_VISION_MODEL_DIR` | `./models/vision` | Optional local model directory |
| `AURA_VISION_DETECTOR_MODEL` | empty | Optional detector model path |
| `AURA_VISION_ALLOWED_SOURCES` | upload,usb_camera,ip_camera,android_camera,simulation | Source types allowed by configuration |

The defaults target CPU-only systems. Settings validate numeric ranges and support environment overrides. The model path is declarative: setting it does not download or load a model.

## Runtime capability reporting

`GET /api/system/capabilities` now distinguishes:

- Optional packages installed: OpenCV and ONNX Runtime.
- Detector model configured versus model file present.
- Implemented upload source versus camera/simulation adapters not yet implemented.
- Configured capture/inference defaults.
- Camera access not started and requires an explicit user action.

The current detector status remains `not_implemented`, even if a model path is supplied, because the inference adapter is a later step. A configured file is not treated as a working detector.

Capability reporting does not enumerate devices, open cameras, connect to RTSP streams, load model weights, or allocate inference sessions.

## Verification

```powershell
pytest -q tests/test_vision_config.py tests/test_capabilities.py
pytest -q
```

No camera or model dependency is required for these tests.