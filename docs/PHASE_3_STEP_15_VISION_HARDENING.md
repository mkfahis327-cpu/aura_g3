# Phase 3 – Step 15: Vision Performance, Privacy and End-to-End Verification

## Purpose
Harden the existing CPU-first vision pipeline. This step adds observable inference latency and failure counters to the bounded real-time worker, and defines repeatable runtime checks for camera sources and perception modes.

## Runtime telemetry
The real-time detection manager exposes:
- submitted, processed, failed and dropped frame counts;
- current and maximum queue size;
- last and rolling-average inference latency (milliseconds);
- bounded latency history (last 100 successful inferences);
- last inference error and tracker status.

The inference queue remains bounded and uses drop-oldest backpressure. A detector exception increments `failed_frames` and is recorded as a diagnostic; it does not terminate the worker. Each successful latest observation includes `inference_ms`.

## CPU-first tuning
Defaults are conservative for CPU-only systems:
- capture: 640×480;
- target capture rate: 15 FPS;
- inference interval: 200 ms;
- queue capacity: 2 frames;
- upload limit: 10 MiB.

Tune through the repository-root `.env` file. For lower CPU load, try 480×360 capture (where supported), 5–10 FPS and 300–500 ms inference intervals. Restart the backend after changing settings. A larger queue can increase latency and memory use; do not increase it just to hide slow inference.

## Privacy and security boundaries
- Camera access is explicit; AURA does not open a camera automatically.
- Face and pose endpoints require explicit consent for each request.
- Face detection reports locations only; identity recognition is not implemented.
- Raw frames are processed in memory and are not stored by the face, pose or scene-understanding paths.
- IP-camera diagnostics redact credentials; do not share a full credential-bearing camera URL.
- Keep the development server on a trusted network. Do not expose camera endpoints publicly without authentication, TLS and firewall controls.

## End-to-end verification checklist
1. Start backend and frontend; confirm `/health` and `/api/vision/detect/status`.
2. Start USB webcam, preview frames, then stop it. Repeat with Android IP Webcam / RTSP source.
3. Enable object detection and confirm boxes, labels, confidence and track IDs update.
4. Enable face detection only after explicit consent; confirm face count/locations without identity labels.
5. Enable pose detection only after explicit consent; confirm landmarks and posture labels.
6. Run **Understand current scene** and confirm the summary and world-entity counts.
7. Disconnect the camera/network while streaming; verify an error is shown, stop the source, then reconnect and start again.
8. Stop detection and camera; confirm no worker remains running and the queue returns to zero.
9. Inspect `/api/world/entities`; confirm object/person records contain normalized image-plane coordinates, not claimed 3D depth.

## Automated verification
Run from repository root:
```powershell
python -m pytest -q tests/test_vision_realtime.py
python -m pytest -q
cd frontend-react
npm test
npm run build
```

Automated tests validate queue bounds, drop-oldest behavior, explicit start/stop, latency telemetry and detector-failure handling. Real camera, network-disconnect and device-reconnect checks must still be performed on the target machine; they cannot be inferred from unit tests.

## Known limitations
- CPU inference speed depends on model, camera resolution and lighting.
- Current scene coordinates are normalized 2D image-plane coordinates; z=0 is a placeholder, not measured depth.
- Static pose labels are not temporal action recognition.
- No face identity recognition or cross-camera identity tracking is provided.
- The current build may emit a Vite large-chunk warning; it is non-fatal, but code splitting can be addressed separately.