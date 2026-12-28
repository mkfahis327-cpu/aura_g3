# Phase 3 – Step 14: Scene Understanding and World Entity Integration

## Purpose
Compose existing object, face-location and pose observations into a structured scene summary and update AURA's shared world-entity store.

## API
`POST /api/vision/scene/understand` accepts a source identifier and optional object, face-location and pose-person observations. Bounding boxes use normalized image coordinates.

The response contains a deterministic natural-language summary, modality counts, object-label counts, updated world entities and explicit privacy metadata.

## World integration
- Object entities use detector track IDs when available, so repeated observations update the same world record for a source.
- Pose observations update anonymous `person` entities with normalized image coordinates and posture labels.
- Face observations contribute only to the anonymous count in the scene summary. Face bounding boxes are not written to the world store.
- Entity coordinates are normalized image-plane centers (x/y); z remains 0 because monocular camera depth is not estimated here.
- This step does not claim 3D reconstruction, identity recognition, cross-camera identity tracking or persistent raw-frame storage.

## Frontend
The Vision Workspace provides an explicit **Understand current scene** action. It sends the latest available observations and displays the scene summary and entity counts. Existing camera and detector controls remain user initiated.

## Verification
Run:
```powershell
python -m pytest -q tests/test_vision_scene_understanding.py
python -m pytest -q
cd frontend-react
npm test
npm run build
```
