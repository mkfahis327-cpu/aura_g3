# AURA Phase 3 — Computer Vision & Visual Intelligence

## Goal

Give AURA a modular perception system that can ingest images and video from uploaded files, USB webcams, Android/IP cameras and simulation cameras; run configurable vision tasks; and publish structured observations for chat, agents and the 3D world. Camera access and inference must be opt-in, observable and independently testable.

## Architecture

```text
React Vision Workspace
  |  camera selection / preview / controls / detections
  v
FastAPI Vision API
  |-- image inspection
  |-- camera session lifecycle
  |-- stream/frame ingestion
  |-- detection and tracking requests
  v
Vision Orchestrator
  |-- Source adapters
  |     |-- uploaded image/video
  |     |-- USB camera (OpenCV)
  |     |-- IP/RTSP camera (OpenCV/FFmpeg)
  |     |-- Android camera (device bridge)
  |     '-- simulation camera (Webots bridge)
  |-- Frame normalization (BGR/RGB, dimensions, timestamps)
  |-- Task pipeline
  |     |-- object detection
  |     |-- face detection/recognition (opt-in, consent-aware)
  |     |-- pose / gesture
  |     |-- tracking
  |     '-- scene description
  '-- Event publisher
        |-- chat context (on request)
        |-- world entity store
        '-- agent/event system
```

## Design boundaries

1. **Source adapters are independent.** A missing camera, Android bridge or Webots installation must not prevent uploaded-image inspection or application startup.
2. **No implicit camera access.** Opening a camera requires an explicit user action and a visible active/stop state. A capability check must never open a device.
3. **Separate capture from inference.** Camera capture produces timestamped frames; inference consumes frames through a bounded queue so slow models cannot grow memory without limit.
4. **Configurable inference providers.** Begin with local OpenCV and ONNX-compatible models. Keep model loading behind task-specific adapters so models can be swapped without changing API or UI contracts.
5. **Structured observations.** Every result carries source ID, frame timestamp, task/model identity, confidence, image dimensions and normalized bounding boxes where applicable.
6. **Graceful optional dependencies.** OpenCV, ONNX Runtime, detector weights and camera bridges are optional. Return explicit capability states and actionable setup errors.
7. **Privacy and safety.** Do not store raw frames by default. Face recognition is disabled unless explicitly configured and user-authorized. No identity inference from appearance. Vision results do not directly trigger physical actions.
8. **Hardware-aware defaults.** Support CPU-only execution and configurable frame size, inference interval and model size. Avoid assuming a dedicated GPU.

## Core contracts

### Frame

- `source_id`: stable identifier for the selected input.
- `timestamp`: capture time in UTC.
- `width`, `height`: frame dimensions.
- `encoding`: explicit pixel format (initially BGR for OpenCV internals).
- `data`: in-memory frame payload; never serialized into logs.

### Observation

- `observation_id`: unique result identifier.
- `source_id` and `timestamp`: origin of the observation.
- `task`: object detection, face detection, pose, gesture, tracking or scene description.
- `model`: configured model identifier.
- `detections`: labels, confidence and normalized `xyxy` boxes.
- `processing_ms`: inference duration.
- `status`: completed, skipped or failed.

### Source lifecycle

`disconnected -> connecting -> ready -> streaming -> stopping -> disconnected`

Failures transition to `error`; a stop request must release the underlying device and worker resources. A source may not be marked connected merely because OpenCV is installed.

## Proposed Phase 3 steps

| Step | Deliverable | Status |
|---|---|---|
| 1 | Vision architecture, source/task contracts, privacy and lifecycle boundaries | Verified |
| 2 | Typed frame, source and observation data models with validation tests | Verified |
| 3 | Vision configuration and truthful runtime capability reporting | Verified |
| 4 | Upload image/video ingestion and frame normalization | Verified |
| 5 | USB webcam source adapter with explicit start/stop and cleanup | Verified in software tests; physical webcam check pending |
| 6 | IP/RTSP camera source adapter and connection diagnostics | Verified with Android IP Webcam |
| 7 | Local object detection adapter and configurable model loading | Verified with YOLOv8n ONNX |
| 8 | Real-time detection API with bounded queues and backpressure | Verified |
| 9 | Object tracking and stable per-session track identifiers | Verified with real-time YOLOv8n inference and session-scoped track ID |
| 10 | React camera selection, preview and capture controls | Verified by user in the React workspace |
| 11 | React live detection overlays and confidence display | Verified by user with live YOLOv8n camera detections |
| 12 | Face detection with privacy controls; recognition remains opt-in | Implemented; local verification pending |
| 13 | Pose and gesture recognition adapter | Planned |
| 14 | Scene summaries and controlled integration with chat/world entities | Planned |
| 15 | Performance, privacy, failure-recovery and end-to-end verification | Planned |

## Current repository baseline

- `POST /api/vision/inspect` accepts JPEG, PNG or WebP images (10 MB limit).
- `backend/app/vision/service.py` uses optional OpenCV to validate/read an image and report dimensions.
- The current inspection response deliberately reports no detector and no objects.
- USB webcam and IP/RTSP camera sessions support explicit start/status/frame/stop lifecycle. Local ONNX object detection is implemented for compatible raw YOLOv5/YOLOv8 exports.
- The real-time inference API accepts uploaded frames through a bounded queue and exposes start/status/frame/latest/stop endpoints. USB/IP camera frame-pump integration and React live vision remain subsequent work.
- Runtime capability reporting must continue to distinguish installed libraries from actual camera connectivity and implemented features.

## Implementation order and verification

Implement and test the contracts before connecting physical sources. Each source adapter must have mocked tests for open/read/stop/error paths. Inference tests should use deterministic fixtures and must not download model weights during normal CI. Add explicit integration tests for a real camera only as opt-in local tests.

For every step run:

```powershell
python -m pip check
pytest -q
cd frontend-react
npm test
npm run build
```

Record actual test results and the tested commit before declaring the phase complete.

### Step 8 — Real-time inference queue

The real-time API uses one background inference worker and a bounded queue sized by
`AURA_VISION_MAX_QUEUE_SIZE`. When the queue is full, the oldest pending frame is
dropped so the newest camera view is prioritized. Queue counters expose submitted,
processed and dropped frames. Camera capture remains explicit; the API does not open
a camera automatically.

Endpoints:

- `POST /api/vision/realtime/start` — start the inference worker.
- `GET /api/vision/realtime/status` — inspect queue and processing counters.
- `POST /api/vision/realtime/frame` — enqueue one uploaded image frame.
- `GET /api/vision/realtime/latest` — retrieve the latest completed observation.
- `POST /api/vision/realtime/stop` — stop and drain the worker.

The queue is bounded and uses drop-oldest backpressure. This endpoint accepts uploaded
frames for deterministic testing; USB/IP camera frame-pump integration and frontend
live overlays are subsequent work.

#### Step 8 verification record

User-reported local verification on 2026-12-25:

- `pytest -q tests/test_vision_realtime.py`: 3 passed.
- `pytest -q`: 99 passed.
- Runtime API check: worker started, one uploaded frame was accepted and processed, latest observation returned a completed YOLOv8n `person` detection (confidence approximately 0.9212), and the worker stopped cleanly.
- Queue counters after the test: 1 submitted, 1 processed, 0 dropped; no reported worker error.

### Step 9 — Object tracking

Next deliverable: associate detections across sequential frames and assign stable track IDs within a source session. Tracking must tolerate short detection gaps, expire stale tracks, reset cleanly when a source session stops, and expose track metadata without claiming persistent identity across sessions.


### Step 9 — Session-scoped object tracking

AURA now has a class-aware IoU tracker for sequential detector observations. It assigns
session-scoped track IDs, matches the best-overlap detections, tolerates configurable
short gaps, expires stale tracks, and starts a fresh ID namespace when a tracking
session resets. Track IDs are not persistent person identities.

The real-time inference worker applies tracking to each completed detection result.
The real-time status response includes tracking session/frame/active-track information.
The tracker is reset when a new worker session starts and after it stops.

Configuration defaults: IoU threshold 0.30 and maximum age 5 frames. The tracker
accepts explicit values when instantiated for tests or future configuration wiring.

Verification to run locally:

```powershell
pytest -q tests/test_vision_tracking.py tests/test_vision_realtime.py
pytest -q
```


### Step 11 — React live detection overlays and confidence display

The React Vision Workspace now has a separate opt-in object-detection control. While detection is active, camera frames are submitted to the existing bounded real-time inference queue. The UI renders normalized YOLO bounding boxes over the matching camera frame, including class labels, confidence percentages and session-scoped track IDs. It also reports the latest object count, inference duration and observed detection update rate.

Detection does not start automatically with the camera. Stopping the camera also stops the real-time inference worker. Raw camera frames are submitted for inference but are not persisted by this UI workflow.

Local verification:

```powershell
cd D:\project\aura_g3\frontend-react
npm test
npm run build
``

Then start the backend and React frontend, connect an IP/USB camera, and explicitly click **Start detection**. Confirm boxes and labels follow objects in the preview, then stop detection and the camera.


### Step 12 — Local face detection with explicit privacy controls

AURA now has a separate local face-detection adapter using OpenCV's bundled frontal-default, frontal-alt2 and profile Haar cascades. It applies grayscale histogram equalization, a more permissive minimum face size and overlap suppression before returning
normalized bounding boxes. Haar Cascade does not produce calibrated confidence
scores, so the UI deliberately does not invent or display a face confidence value.

API:

- `GET /api/vision/faces/status` — report OpenCV availability and lazy model state.
- `POST /api/vision/faces/detect` — process one JPEG, PNG or WebP frame. The request
  must include `consent=true`; otherwise the API returns HTTP 403.

The React Vision Workspace has a separate **Enable face detection** / **Disable face
detection** control. Clicking Enable is the explicit, session-scoped consent action.
While enabled, the browser sends current camera frames to the local AURA backend for
face-location detection. Face detection and YOLO object detection are mutually
exclusive in this UI to avoid competing CPU inference loops.

Privacy boundaries:

- No raw frame or face crop is persisted by the face-detection endpoint.
- Audit events record only face count, source label and the non-persistence flag.
- No biometric templates, face embeddings, names or identity matches are created.
- Face recognition is not implemented; there is no recognition endpoint or model.
- Face detection stops when the user disables it or stops the camera.
- Haar Cascade does not provide a calibrated confidence score.

Local verification:

```powershell
pytest -q tests/test_vision_face_detection.py
pytest -q
python -m pip check
cd frontend-react
npm test
npm run build
``

Then start the backend and React frontend, connect a camera, and explicitly click
**Enable face detection**. Confirm purple face boxes appear where faces are detected.
Click **Disable face detection** and confirm the feed continues without face overlays.


#### Step 12 detection tuning

The initial single frontal cascade could miss faces under uneven lighting, lower
resolution or non-frontal angles. The detector now loads the frontal-default,
frontal-alt2 and profile cascades, applies histogram equalization, uses a smaller
minimum face window, and merges overlapping boxes from the cascades. It remains
a lightweight CPU detector; it is not expected to match modern neural face
detectors in difficult poses or lighting.
