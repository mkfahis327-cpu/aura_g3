# Phase 3 – Step 13 Extension: Fine-Grained Hand Gesture Recognition

AURA adds a separate MediaPipe Hand Landmarker pipeline alongside the existing YOLOv8n-pose body-posture detector.

## Model setup (Windows PowerShell)

Run from the repository root:

```powershell
New-Item -ItemType Directory -Force models\vision | Out-Null
$ModelPath = "models\vision\hand_landmarker.task"
$ModelUrl = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
Invoke-WebRequest -Uri $ModelUrl -OutFile $ModelPath
if ((Get-Item $ModelPath).Length -lt 1000000) {
    Remove-Item $ModelPath
    throw "Hand model download is incomplete."
}
```

The model is not committed to Git. Set `AURA_VISION_HAND_MODEL_PATH` to use another compatible MediaPipe Hand Landmarker task model.

## Runtime and output

- MediaPipe Tasks runs on CPU and is loaded lazily on the first opted-in frame.
- Up to two hands are returned, each with 21 normalized landmarks and pixel coordinates.
- Handedness, finger extension states, a static gesture label and a coarse palm-orientation estimate are returned.
- Static labels: `open_palm`, `fist`, `thumbs_up`, `thumbs_down`, `pointing`, `victory`, `three_fingers`, `four_fingers`, `ok`, `rock_on`, and `unknown`.
- The orientation estimate is approximate and depends on hand visibility, camera angle and landmark quality. It is not a medical or safety measurement.
- Frames are processed in memory and are not stored. The endpoint requires explicit `consent=true` on every request. No identity recognition is performed.

## API

- `GET /api/vision/hands/status`
- `POST /api/vision/hands/detect` (multipart image + explicit `consent=true`)

## Verification

```powershell
python -m pytest -q tests/test_vision_hand_gesture.py
python -m pytest -q tests/test_platform.py
python -m pytest -q
```
