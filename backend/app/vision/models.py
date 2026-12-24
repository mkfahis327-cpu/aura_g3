"""Validated data contracts shared by AURA's vision source and inference layers."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator


class VisionSourceType(str, Enum):
    UPLOAD = "upload"
    USB_CAMERA = "usb_camera"
    IP_CAMERA = "ip_camera"
    ANDROID_CAMERA = "android_camera"
    SIMULATION = "simulation"


class VisionSourceState(str, Enum):
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    READY = "ready"
    STREAMING = "streaming"
    STOPPING = "stopping"
    ERROR = "error"


class PixelEncoding(str, Enum):
    BGR = "bgr"
    RGB = "rgb"
    GRAY = "gray"


class ObservationStatus(str, Enum):
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


class VisionSource(BaseModel):
    """A configured input source; this model never opens a device."""

    model_config = ConfigDict(use_enum_values=True)

    source_id: str = Field(min_length=1, max_length=100)
    source_type: VisionSourceType
    state: VisionSourceState = VisionSourceState.DISCONNECTED
    uri: str | None = Field(default=None, max_length=2048)
    camera_index: int | None = Field(default=None, ge=0)
    label: str | None = Field(default=None, max_length=200)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_source_locator(self):
        if self.source_type == VisionSourceType.USB_CAMERA and self.camera_index is None:
            raise ValueError("USB camera sources require camera_index.")
        if self.source_type in {
            VisionSourceType.IP_CAMERA,
            VisionSourceType.ANDROID_CAMERA,
        } and not self.uri:
            raise ValueError("Network and Android camera sources require uri.")
        return self


class VisionFrame(BaseModel):
    """Internal frame envelope. Pixel bytes are excluded from API serialization."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    frame_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=100)
    source_id: str = Field(min_length=1, max_length=100)
    captured_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    width: int = Field(gt=0, le=16384)
    height: int = Field(gt=0, le=16384)
    encoding: PixelEncoding = PixelEncoding.BGR
    data: bytes = Field(min_length=1, exclude=True, repr=False)


class BoundingBox(BaseModel):
    """Normalized xyxy coordinates in the inclusive [0, 1] image range."""

    x1: float = Field(ge=0, le=1)
    y1: float = Field(ge=0, le=1)
    x2: float = Field(ge=0, le=1)
    y2: float = Field(ge=0, le=1)

    @model_validator(mode="after")
    def validate_corner_order(self):
        if self.x2 <= self.x1 or self.y2 <= self.y1:
            raise ValueError("Bounding box must have positive width and height.")
        return self


class VisionDetection(BaseModel):
    detection_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=120)
    confidence: float = Field(ge=0, le=1)
    bbox: BoundingBox
    track_id: str | None = Field(default=None, max_length=100)
    attributes: dict[str, Any] = Field(default_factory=dict)


class VisionObservation(BaseModel):
    observation_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1, max_length=100)
    source_id: str = Field(min_length=1, max_length=100)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    task: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    status: ObservationStatus = ObservationStatus.COMPLETED
    detections: list[VisionDetection] = Field(default_factory=list, max_length=1000)
    processing_ms: float = Field(default=0, ge=0)
    image_width: int | None = Field(default=None, gt=0, le=16384)
    image_height: int | None = Field(default=None, gt=0, le=16384)
    error: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_status_details(self):
        if self.status == ObservationStatus.FAILED and not self.error:
            raise ValueError("Failed observations must include an error message.")
        if self.status != ObservationStatus.FAILED and self.error:
            raise ValueError("Only failed observations may include an error message.")
        return self
