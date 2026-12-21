from datetime import datetime, timezone
from pydantic import BaseModel, Field

class WorldEntity(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=200)
    kind: str = Field(default="object", max_length=80)
    x: float = 0
    y: float = 0
    z: float = 0
    confidence: float = Field(default=1.0, ge=0, le=1)
    properties: dict = Field(default_factory=dict)
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
