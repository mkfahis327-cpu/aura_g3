"""Session-scoped IoU object tracker for detector observations."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4
from typing import Iterable

from backend.app.vision.models import VisionDetection


@dataclass
class _Track:
    track_id: str
    label: str
    bbox: tuple[float, float, float, float]
    last_seen_frame: int


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    return intersection / max(area_a + area_b - intersection, 1e-9)


class ObjectTracker:
    """Greedy class-aware IoU tracker; IDs are unique only within one session."""

    def __init__(self, iou_threshold: float = 0.3, max_age: int = 5):
        if not 0.0 <= iou_threshold <= 1.0:
            raise ValueError("iou_threshold must be between 0 and 1.")
        if max_age < 0:
            raise ValueError("max_age must be zero or greater.")
        self.iou_threshold = iou_threshold
        self.max_age = max_age
        self.reset()

    def reset(self) -> None:
        self._session_id = uuid4().hex[:8]
        self._frame_index = 0
        self._next_id = 1
        self._tracks: dict[str, _Track] = {}

    @staticmethod
    def _box(detection: VisionDetection) -> tuple[float, float, float, float]:
        box = detection.bbox
        return (box.x1, box.y1, box.x2, box.y2)

    def update(self, detections: Iterable[VisionDetection]) -> list[VisionDetection]:
        current = list(detections)
        self._frame_index += 1
        candidates: list[tuple[float, str, int]] = []
        for track_id, track in self._tracks.items():
            if self._frame_index - track.last_seen_frame > self.max_age + 1:
                continue
            for index, detection in enumerate(current):
                if detection.label != track.label:
                    continue
                overlap = _iou(track.bbox, self._box(detection))
                if overlap >= self.iou_threshold:
                    candidates.append((overlap, track_id, index))

        # Highest-overlap pairs win; each existing track and new detection is used once.
        candidates.sort(reverse=True)
        matched_tracks: set[str] = set()
        matched_detections: set[int] = set()
        assignments: dict[int, str] = {}
        for _, track_id, index in candidates:
            if track_id in matched_tracks or index in matched_detections:
                continue
            matched_tracks.add(track_id)
            matched_detections.add(index)
            assignments[index] = track_id

        updated: list[VisionDetection] = []
        for index, detection in enumerate(current):
            track_id = assignments.get(index)
            if track_id is None:
                track_id = f"{self._session_id}-{self._next_id:06d}"
                self._next_id += 1
            box = self._box(detection)
            self._tracks[track_id] = _Track(track_id, detection.label, box, self._frame_index)
            updated.append(detection.model_copy(update={"track_id": track_id}))

        expired = [
            track_id for track_id, track in self._tracks.items()
            if self._frame_index - track.last_seen_frame > self.max_age
        ]
        for track_id in expired:
            self._tracks.pop(track_id, None)
        return updated

    def status(self) -> dict:
        return {
            "session_id": self._session_id,
            "frame_index": self._frame_index,
            "active_tracks": len(self._tracks),
            "iou_threshold": self.iou_threshold,
            "max_age_frames": self.max_age,
        }
