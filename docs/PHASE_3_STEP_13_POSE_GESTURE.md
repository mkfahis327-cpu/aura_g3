# Phase 3 – Step 13: OpenCV Pose and Gesture Recognition

AURA uses OpenCV DNN with a YOLOv8n-pose ONNX model. The model estimates 17 COCO body keypoints; AURA derives a small set of transparent body-posture labels from those keypoints.

## Model setup (Windows PowerShell)

Run from the repository root:

```powershell
New-Item -ItemType Directory -Force models\vision | Out-Null
$ModelPath = "models\vision\yolov8n-pose.onnx"
$ModelUrl = "https://huggingface.co/unileon-robotics/YOLO8-ONNX/resolve/main/yolov8n-pose.onnx"
Invoke-WebRequest -Uri $ModelUrl -OutFile $ModelPath
if ((Get-Item $ModelPath).Length -lt 1000000) {
    Remove-Item $ModelPath
    throw "Pose model download is incomplete."
}
```

The model is not committed to Git. This ONNX export is distributed under AGPL-3.0; review the model license before redistributing AURA or offering it as a network service. Set `AURA_VISION_POSE_MODEL_PATH` to use another compatible YOLOv8-pose ONNX export. The default path is `models/vision/yolov8n-pose.onnx`.

## Runtime

- OpenCV DNN reads the ONNX model and uses the OpenCV CPU backend.
- Frames are decoded and normalized in memory; no raw frames or pose crops are saved.
- Each detected person returns a normalized bounding box and 17 normalized COCO keypoints with model visibility scores.
- Gesture labels are rule-based: `arms_raised`, `t_pose`, `hands_on_hips`, or `unknown`.
- These are body postures, not fine-grained finger/hand gestures.
- Identity recognition and person re-identification are not implemented.

## API

- `GET /api/vision/pose/status`
- `POST /api/vision/pose/detect` (multipart image + explicit `consent=true`)

The endpoint requires an image/jpeg, image/png, or image/webp upload and returns pose metadata only.

## Verification

```powershell
python -m pytest -q tests/test_vision_pose_gesture.py
python -m pytest -q
```
