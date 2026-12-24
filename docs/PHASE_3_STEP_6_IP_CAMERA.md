# Phase 3 — Step 6: IP / RTSP Camera Source Adapter

## Delivered

- Added an explicitly started IP camera adapter for RTSP, RTSPS, HTTP and HTTPS video streams.
- Added connection diagnostics including connection latency, OpenCV backend and actionable failure messages.
- Camera credentials, URL paths, query strings and fragments are not returned in source status; only scheme, host and optional port are exposed.
- Start verifies that a frame can be read before reporting the source as streaming. Stop releases the capture handle.
- Camera access is opt-in and respects `AURA_VISION_ALLOWED_SOURCES`.

## API

- `GET /api/vision/ip/status`: source state and redacted diagnostics; does not connect.
- `POST /api/vision/ip/start`: JSON body `{"uri":"rtsp://camera-host:554/stream"}`; explicitly connects.
- `GET /api/vision/ip/frame`: captures one frame and returns metadata plus a transient base64 JPEG.
- `POST /api/vision/ip/stop`: releases the stream.

Use a camera's RTSP/HTTP stream URL, not its web administration page. Keep credentials in a local environment or private request; never commit them. OpenCV/FFmpeg codec and transport support depends on the installed build and camera.

## Local test

~~~powershell
$body = @{ uri = "rtsp://CAMERA_IP:554/STREAM_PATH" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/vision/ip/start" -ContentType "application/json" -Body $body
Invoke-RestMethod "http://127.0.0.1:8000/api/vision/ip/status"
$frame = Invoke-RestMethod "http://127.0.0.1:8000/api/vision/ip/frame"
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/vision/ip/stop"
~~~

## Boundaries

This adapter does not scan the LAN, guess camera credentials, store video, run object detection or expose a continuous WebSocket stream. Do not publish camera URLs or credentials. Use a trusted network and a camera account with view-only permissions where possible.

## Tests

~~~powershell
pytest -q tests/test_ip_camera.py
pytest -q
python -m pip check
~~~

Tests use mocked OpenCV and do not require a physical network camera.
