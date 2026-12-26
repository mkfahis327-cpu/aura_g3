"""Privacy-conscious face detection response contracts. No identity data is represented."""
from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field

from backend.app.vision.models import BoundingBox


class FaceDetection(BaseModel):
    detection_id: str = Field(default_factory=lambda: str(uuid4()))
    label: str = "face"
    bbox: BoundingBox


class FaceDetectionObservation(BaseModel):
    observation_id: str = Field(default_factory=lambda: str(uuid4()))
    source_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    task: str = "face_detection"
    model: str
    status: str = "completed"
    faces: list[FaceDetection] = Field(default_factory=list)
    processing_ms: float = Field(ge=0)
    image_width: int = Field(gt=0)
    image_height: int = Field(gt=0)
    privacy: dict[str, object] = Field(default_factory=lambda: {
        "raw_frame_persisted": False,
        "biometric_template_created": False,
        "identity_recognition": "not_implemented",
    })
