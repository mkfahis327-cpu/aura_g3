"""Upload ingestion and frame normalization for AURA vision."""

from pathlib import Path
from uuid import uuid4


def _opencv():
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(
            "Computer vision is optional. Install opencv-python to enable image/video ingestion."
        ) from exc
    return cv2


def normalize_image(data: bytes, source_id: str = "upload") -> dict:
    """Decode an uploaded image and return a validated in-memory frame envelope."""
    if not data:
        raise ValueError("The uploaded image is empty.")

    import numpy as np
    from backend.app.vision.models import PixelEncoding, VisionFrame

    cv2 = _opencv()
    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("The uploaded file is not a readable image.")

    height, width = image.shape[:2]
    ok, encoded = cv2.imencode(".jpg", image)
    if not ok:
        raise ValueError("The image could not be normalized.")
    frame = VisionFrame(
        source_id=source_id,
        width=int(width),
        height=int(height),
        encoding=PixelEncoding.BGR,
        data=encoded.tobytes(),
    )
    return {
        "frame": frame,
        "width": int(width),
        "height": int(height),
        "channels": int(image.shape[2]) if len(image.shape) > 2 else 1,
        "encoding": PixelEncoding.BGR.value,
        "normalized_format": "jpeg",
    }


def inspect_image(path: str) -> dict:
    """Retain the original image-inspection response while using shared decoding."""
    data = Path(path).read_bytes()
    result = normalize_image(data)
    return {
        "width": result["width"],
        "height": result["height"],
        "channels": result["channels"],
        "detector": "none",
        "objects": [],
        "note": "Image dimensions verified; object detection model is not configured.",
    }


def ingest_video(
    path: str,
    source_id: str = "upload",
    frame_interval_ms: int = 1000,
    max_frames: int = 30,
) -> dict:
    """Sample a video into normalized JPEG-backed VisionFrame envelopes."""
    if frame_interval_ms < 1:
        raise ValueError("frame_interval_ms must be at least 1.")
    if max_frames < 1 or max_frames > 300:
        raise ValueError("max_frames must be between 1 and 300.")

    cv2 = _opencv()
    from backend.app.vision.models import PixelEncoding, VisionFrame

    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        capture.release()
        raise ValueError("The uploaded video could not be opened or decoded.")

    frames = []
    try:
        fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        duration_ms = int(frame_count / fps * 1000) if fps > 0 and frame_count > 0 else None
        interval_frames = max(1, round(fps * frame_interval_ms / 1000)) if fps > 0 else 1
        frame_index = 0

        while len(frames) < max_frames:
            ok, image = capture.read()
            if not ok:
                break
            if frame_index % interval_frames == 0:
                height, width = image.shape[:2]
                encoded_ok, encoded = cv2.imencode(".jpg", image)
                if not encoded_ok:
                    raise ValueError("A video frame could not be normalized.")
                frame = VisionFrame(
                    source_id=source_id,
                    width=int(width),
                    height=int(height),
                    encoding=PixelEncoding.BGR,
                    data=encoded.tobytes(),
                )
                frames.append({
                    "frame": frame,
                    "frame_index": frame_index,
                    "timestamp_ms": round(frame_index / fps * 1000) if fps > 0 else None,
                    "width": int(width),
                    "height": int(height),
                    "encoding": PixelEncoding.BGR.value,
                    "normalized_format": "jpeg",
                })
            frame_index += 1
    finally:
        capture.release()

    if not frames:
        raise ValueError("The uploaded video contains no readable frames.")
    return {
        "source_id": source_id,
        "fps": fps if fps > 0 else None,
        "duration_ms": duration_ms,
        "frame_interval_ms": frame_interval_ms,
        "frame_count": len(frames),
        "frames": frames,
        "truncated": len(frames) >= max_frames,
    }


def frame_summary(frame_result: dict) -> dict:
    """Serialize frame metadata without exposing raw pixel bytes."""
    frame = frame_result["frame"]
    return {
        **{key: value for key, value in frame_result.items() if key != "frame"},
        "frame": frame.model_dump(mode="json", exclude={"data"}),
    }
