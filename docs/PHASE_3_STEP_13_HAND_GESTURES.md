# Phase 3 – Step 13 Extension: Fine-Grained Hand Gesture Recognition

AURA uses MediaPipe Gesture Recognizer for pretrained static-gesture classification and 21-point hand landmarks. This replaces the previous hand-written finger-distance classifier as the primary source of gesture labels. A conservative 3-D joint-angle fallback is used only when the pretrained model does not return a supported confident label.

## Model setup (Windows PowerShell)

Run from the repository root:

```powershell
New-Item -ItemType Directory -Force models\vision | Out-Null
$ModelPath = "models\vision\gesture_recognizer.task"
$ModelUrl = "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task"
Invoke-WebRequest -Uri $ModelUrl -OutFile $ModelPath
if ((Get-Item $ModelPath).Length -lt 1000000) {
    Remove-Item $ModelPath
    throw "Gesture model download is incomplete."
}
```

The model is not committed to Git. By default AURA loads `models/vision/gesture_recognizer.task`. Set `AURA_VISION_GESTURE_MODEL_PATH` to use another compatible MediaPipe Gesture Recognizer task model. The previous `hand_landmarker.task` file is no longer sufficient by itself because it does not contain the pretrained gesture classifier.

## Runtime and output

- MediaPipe Gesture Recognizer runs on CPU and is loaded lazily on the first opted-in frame.
- Up to two hands are returned, each with 21 normalized landmarks and pixel coordinates.
- The pretrained classifier recognizes Open Palm, Closed Fist, Thumb Up, Thumb Down, Pointing Up, Victory and I Love You.
- A 3-D joint-angle fallback attempts OK, three/four fingers and rock-on patterns when the pretrained classifier does not return a supported confident label. These fallback labels are less reliable than pretrained classes.
- Each hand returns `gesture_confidence`, `gesture_source`, the raw model category and score, handedness, finger states and a coarse palm-orientation estimate.
- Labels below the model confidence threshold do not override the fallback. The orientation estimate remains advisory, not a safety measurement.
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
