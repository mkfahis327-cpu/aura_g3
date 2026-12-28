"""Privacy-conscious scene composition and world-entity integration."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field, field_validator

from backend.app.world.models import WorldEntity
from backend.app.world.store import upsert_entity


class SceneItem(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    confidence: float = Field(default=1.0, ge=0, le=1)
    bbox: dict[str, float]
    track_id: str | None = Field(default=None, max_length=100)
    attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, value):
        required = {"x1", "y1", "x2", "y2"}
        if not required.issubset(value):
            raise ValueError("bbox requires x1, y1, x2 and y2.")
        coords = [float(value[key]) for key in ("x1", "y1", "x2", "y2")]
        if any(number < 0 or number > 1 for number in coords):
            raise ValueError("bbox coordinates must be normalized between 0 and 1.")
        if coords[2] <= coords[0] or coords[3] <= coords[1]:
            raise ValueError("bbox must have positive width and height.")
        return {key: float(value[key]) for key in required}


class ScenePerson(BaseModel):
    confidence: float = Field(default=1.0, ge=0, le=1)
    bbox: dict[str, float]
    gestures: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, value):
        return SceneItem(label="person", bbox=value).bbox


class SceneRequest(BaseModel):
    source_id: str = Field(min_length=1, max_length=100)
    objects: list[SceneItem] = Field(default_factory=list, max_length=1000)
    faces: list[SceneItem] = Field(default_factory=list, max_length=100)
    people: list[ScenePerson] = Field(default_factory=list, max_length=100)


def _safe_id(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_.:-]+", "-", value).strip("-")
    return cleaned[:90] or "item"


def _world_id(source_id: str, key: str) -> str:
    return f"vision:{_safe_id(source_id)[:45]}:{_safe_id(key)[:45]}"


def _center(bbox: dict[str, float]) -> tuple[float, float]:
    return ((bbox["x1"] + bbox["x2"]) / 2, (bbox["y1"] + bbox["y2"]) / 2)


def understand_scene(request: SceneRequest) -> dict:
    """Compose current observations; persist object/person metadata, never frames or face boxes."""
    observed_at = datetime.now(timezone.utc)
    entities: list[dict] = []

    for index, item in enumerate(request.objects):
        x, y = _center(item.bbox)
        stable_key = item.track_id or f"object-{index}-{item.label}"
        entity = WorldEntity(
            id=_world_id(request.source_id, stable_key),
            label=item.label,
            kind="object",
            x=x,
            y=y,
            z=0.0,
            confidence=item.confidence,
            observed_at=observed_at,
            properties={
                "source": "vision",
                "source_id": request.source_id,
                "track_id": item.track_id,
                "bbox": item.bbox,
                "attributes": item.attributes,
            },
        )
        entities.append(upsert_entity(entity))

    for index, person in enumerate(request.people):
        x, y = _center(person.bbox)
        entity = WorldEntity(
            id=_world_id(request.source_id, f"person-{index}"),
            label="Person",
            kind="person",
            x=x,
            y=y,
            z=0.0,
            confidence=person.confidence,
            observed_at=observed_at,
            properties={
                "source": "vision",
                "source_id": request.source_id,
                "bbox": person.bbox,
                "gestures": person.gestures,
                "identity": "unknown",
            },
        )
        entities.append(upsert_entity(entity))

    object_labels: dict[str, int] = {}
    for item in request.objects:
        object_labels[item.label] = object_labels.get(item.label, 0) + 1

    object_text = ", ".join(
        f"{count} {label}{'' if count == 1 else 's'}"
        for label, count in sorted(object_labels.items())
    )
    parts = []
    if request.people:
        parts.append(f"{len(request.people)} {'person' if len(request.people) == 1 else 'people'} detected")
    if object_text:
        parts.append(object_text)
    if request.faces:
        parts.append(f"{len(request.faces)} face {'location' if len(request.faces) == 1 else 'locations'} detected (not identified)")
    if not parts:
        parts.append("No objects, people or face locations were supplied in this scene.")
    summary = "Scene: " + "; ".join(parts) + "."

    return {
        "source_id": request.source_id,
        "observed_at": observed_at.isoformat(),
        "summary": summary,
        "counts": {
            "objects": len(request.objects),
            "people": len(request.people),
            "face_locations": len(request.faces),
            "world_entities_upserted": len(entities),
        },
        "object_labels": object_labels,
        "entities": entities,
        "privacy": {
            "raw_frame_persisted": False,
            "face_boxes_persisted": False,
            "identity_recognition": "not_implemented",
        },
    }
