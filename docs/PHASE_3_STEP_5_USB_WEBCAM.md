# Phase 3 — Step 5: USB Webcam Source Adapter

## Delivered

- Added an explicit USB webcam manager with a lock-protected lifecycle.
- Added `GET /api/vision/usb/status`, `POST /api/vision/usb/start?camera_index=0`, `GET /api/vision/usb/frame`, and `POST /api/vision/usb/stop`.
- Camera access occurs only after the explicit start request. Importing the module or checking capabilities does not open a device.
- Capture dimensions and target FPS use the Phase 3 vision settings.
- Frames are normalized to JPEG-backed BGR `VisionFrame` metadata. The frame endpoint includes JPEG bytes as base64 for an explicitly requested frame; callers should treat it as transient camera data.
- Stop and failed-open paths release the OpenCV capture handle.
- USB camera access can be disabled through `AURA_VISION_ALLOWED_SOURCES`.

## Local use

Start AURA, then explicitly open camera index 0:

```powershell
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/vision/usb/start?camera_index=0"
Invoke-RestMethod "http://127.0.0.1:8000/api/vision/usb/status"
$frame = Invoke-RestMethod "http://127.0.0.1:8000/api/vision/usb/frame"
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/vision/usb/stop"
```

Camera index 0 is only an example; try 1 if Windows enumerates the webcam at another index. Close other applications that may be using the camera.

## API

- `GET /api/vision/usb/status`: current source state; does not access the device.
- `POST /api/vision/usb/start?camera_index=N`: explicitly opens the selected device.
- `GET /api/vision/usb/frame`: captures one frame; returns metadata and a base64 JPEG.
- `POST /api/vision/usb/stop`: releases the device and returns to disconnected.

## Boundaries

This step provides single-frame capture on demand, not a continuous streaming endpoint, object detection, tracking, or React preview. Those are later Phase 3 steps. OpenCV camera indices and drivers vary by machine. No physical action is triggered by camera content.

## Tests

```powershell
pytest -q tests/test_usb_camera.py tests/test_capabilities.py
pytest -q
python -m pip check
```

Unit tests use a fake OpenCV capture and do not require a physical webcam. Verify actual camera access separately on the target Windows machine.
