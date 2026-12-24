# Phase 3 — Step 4: Image and Video Ingestion

## Delivered

- Added `POST /api/vision/ingest/image` for JPEG, PNG and WebP uploads.
- Added `POST /api/vision/ingest/video` for MP4, WebM, MOV and AVI uploads.
- Both endpoints enforce the configured `AURA_VISION_MAX_UPLOAD_BYTES` limit.
- OpenCV decodes uploads and normalizes sampled frames to JPEG-backed, BGR `VisionFrame` envelopes.
- Video sampling is bounded by `AURA_VISION_VIDEO_FRAME_INTERVAL_MS` and `AURA_VISION_VIDEO_MAX_FRAMES`.
- Video capture handles are released in a `finally` block; temporary upload files are deleted after processing.
- API responses include frame metadata only. Raw pixel bytes are excluded from serialization and are not persisted.
- Existing `POST /api/vision/inspect` remains available for backward compatibility.

## Configuration

| Environment variable | Default | Purpose |
|---|---:|---|
| `AURA_VISION_VIDEO_FRAME_INTERVAL_MS` | 1000 | Sample one frame approximately every second |
| `AURA_VISION_VIDEO_MAX_FRAMES` | 30 | Maximum sampled frames returned per video |

The existing upload size limit applies to both image and video endpoints. Increase it only when the expected upload size and available memory justify doing so.

## API examples

Image:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/vision/ingest/image" -F "file=@.sample.jpg"
```

Video:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/vision/ingest/video" -F "file=@.sample.mp4"
```

## Boundaries

- OpenCV is optional; endpoints return an explicit setup error when it is unavailable.
- This step processes uploaded files only. It does not open webcams, connect to IP cameras, run object detection, or store uploaded media.
- The frame cap bounds response size and CPU work, but the upload is still read into memory up to the configured upload limit.
- Video decoding depends on the codecs available in the installed OpenCV build.

## Verification

```powershell
pytest -q tests/test_vision_ingestion.py
pytest -q
```

Use a short local MP4/MOV/WebM sample to verify codec compatibility on the target machine.
