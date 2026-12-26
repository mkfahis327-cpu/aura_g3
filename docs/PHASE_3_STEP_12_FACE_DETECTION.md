# Phase 3 – Step 12: Privacy-conscious face detection

AURA uses OpenCV YuNet for local CPU face-location detection. The implementation supports OpenCV 5 builds that expose `FaceDetectorYN`, and retains a Haar Cascade fallback for older OpenCV builds. It does not identify people, create biometric templates, or persist raw camera frames.

## YuNet model setup (Windows PowerShell)

From the repository root, download the official OpenCV Zoo dynamic-input YuNet model:

```powershell
New-Item -ItemType Directory -Force models\vision | Out-Null
$ModelPath = "models\vision\face_detection_yunet_2026may.onnx"
$ModelUrl = "https://media.githubusercontent.com/media/opencv/opencv_zoo/47534e27c9851bb1128ccc0102f1145e27f23f98/models/face_detection_yunet/face_detection_yunet_2026may.onnx"
Invoke-WebRequest -Uri $ModelUrl -OutFile $ModelPath
$ExpectedSha256 = "ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0"
$ActualSha256 = (Get-FileHash $ModelPath -Algorithm SHA256).Hash.ToLower()
if ($ActualSha256 -ne $ExpectedSha256) {
    Remove-Item $ModelPath
    throw "YuNet model checksum mismatch. The downloaded file was removed."
}
```

The model is from the OpenCV Zoo YuNet project and is distributed under the MIT license. The pinned upstream revision and SHA-256 above make the downloaded model reproducible. The 2026 model has dynamic input dimensions for OpenCV 5's ONNX Runtime engine.

## Optional model path override

Set `AURA_VISION_FACE_MODEL_PATH` to the full ONNX model path if the model is stored outside the repository's `models/vision` directory.

## Runtime verification

With the virtual environment activated:

```powershell
python -c "from backend.app.vision.face_detection import OpenCVFaceDetector; d=OpenCVFaceDetector(); print(d._load_detector()[1]); print(d.status())"
python -m pytest -q tests/test_vision_face_detection.py
```

The status should report `loaded: true` after the detector is initialized. A successful camera test additionally requires starting a USB or IP camera source and explicitly enabling face detection in the React Vision workspace.

## Privacy boundary

- Face detection returns normalized bounding boxes only.
- Identity recognition is not implemented.
- No face crops, biometric templates, or raw frames are persisted by this detector.
- Face detection remains opt-in and requires explicit consent.
