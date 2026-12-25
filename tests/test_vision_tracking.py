from backend.app.vision.models import BoundingBox, VisionDetection
from backend.app.vision.tracking import ObjectTracker


def detection(label="person", x1=0.1, y1=0.1, x2=0.4, y2=0.5):
    return VisionDetection(
        label=label,
        confidence=0.9,
        bbox=BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
    )


def test_tracker_keeps_id_for_overlapping_detection():
    tracker = ObjectTracker(iou_threshold=0.3, max_age=3)
    first = tracker.update([detection()])[0]
    second = tracker.update([detection(x1=0.11, y1=0.1, x2=0.41, y2=0.5)])[0]
    assert first.track_id == second.track_id


def test_tracker_assigns_different_ids_to_different_objects():
    tracker = ObjectTracker()
    first, second = tracker.update([
        detection(x1=0.0, x2=0.2),
        detection(x1=0.7, x2=0.9),
    ])
    assert first.track_id != second.track_id


def test_tracker_does_not_match_different_classes():
    tracker = ObjectTracker()
    first = tracker.update([detection("person")])[0]
    second = tracker.update([detection("car")])[0]
    assert first.track_id != second.track_id


def test_tracker_recovers_track_after_short_detection_gap():
    tracker = ObjectTracker(max_age=2)
    first = tracker.update([detection()])[0]
    tracker.update([])
    recovered = tracker.update([detection()])[0]
    assert recovered.track_id == first.track_id


def test_tracker_expires_stale_tracks():
    tracker = ObjectTracker(max_age=1)
    first = tracker.update([detection()])[0]
    tracker.update([])
    tracker.update([])
    tracker.update([])
    assert tracker.status()["active_tracks"] == 0
    next_detection = tracker.update([detection()])[0]
    assert next_detection.track_id != first.track_id


def test_tracker_reset_starts_new_session():
    tracker = ObjectTracker()
    first = tracker.update([detection()])[0]
    old_session = tracker.status()["session_id"]
    tracker.reset()
    second = tracker.update([detection()])[0]
    assert tracker.status()["session_id"] != old_session
    assert second.track_id != first.track_id


def test_tracker_validates_configuration():
    import pytest
    with pytest.raises(ValueError):
        ObjectTracker(iou_threshold=1.1)
    with pytest.raises(ValueError):
        ObjectTracker(max_age=-1)
