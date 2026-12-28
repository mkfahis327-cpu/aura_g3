import pytest

from backend.app.vision.scene_understanding import SceneRequest, understand_scene


def _bbox(x1=0.1, y1=0.2, x2=0.4, y2=0.7):
    return {"x1": x1, "y1": y1, "x2": x2, "y2": y2}


def test_scene_summary_counts_objects_people_and_anonymous_faces(monkeypatch):
    stored = []
    monkeypatch.setattr("backend.app.vision.scene_understanding.upsert_entity",
                        lambda entity: stored.append(entity.model_dump(mode="json")) or entity.model_dump(mode="json"))
    request = SceneRequest(
        source_id="camera-1",
        objects=[{"label": "person", "confidence": 0.91, "bbox": _bbox()}],
        faces=[{"label": "face", "bbox": _bbox(0.2, 0.1, 0.3, 0.3)}],
        people=[{"confidence": 0.88, "bbox": _bbox(), "gestures": ["arms_raised"]}],
    )
    result = understand_scene(request)
    assert result["counts"] == {
        "objects": 1, "people": 1, "face_locations": 1, "world_entities_upserted": 2
    }
    assert "1 person detected" in result["summary"]
    assert "1 face location detected (not identified)" in result["summary"]
    assert len(stored) == 2


def test_scene_persists_objects_and_people_but_not_face_boxes(monkeypatch):
    stored = []
    monkeypatch.setattr("backend.app.vision.scene_understanding.upsert_entity",
                        lambda entity: stored.append(entity.model_dump(mode="json")) or entity.model_dump(mode="json"))
    result = understand_scene(SceneRequest(
        source_id="usb-camera",
        objects=[{"label": "cup", "bbox": _bbox(), "track_id": "track-7"}],
        faces=[{"label": "face", "bbox": _bbox(0.5, 0.1, 0.7, 0.3)}],
        people=[{"bbox": _bbox(), "gestures": ["standing"]}],
    ))
    assert {item["kind"] for item in stored} == {"object", "person"}
    assert all("face" not in item["kind"] for item in stored)
    assert result["privacy"]["face_boxes_persisted"] is False
    assert result["privacy"]["raw_frame_persisted"] is False
    assert all("identity" not in item["properties"] or item["properties"]["identity"] == "unknown"
               for item in stored)


def test_scene_entity_ids_are_source_scoped_and_track_stable(monkeypatch):
    stored = []
    monkeypatch.setattr("backend.app.vision.scene_understanding.upsert_entity",
                        lambda entity: stored.append(entity.model_dump(mode="json")) or entity.model_dump(mode="json"))
    request = SceneRequest(source_id="cam A", objects=[
        {"label": "bottle", "bbox": _bbox(), "track_id": "42"}
    ])
    first = understand_scene(request)
    second = understand_scene(request)
    assert first["entities"][0]["id"] == second["entities"][0]["id"]
    assert first["entities"][0]["id"].startswith("vision:cam-A:")


def test_scene_empty_observations_return_truthful_summary(monkeypatch):
    monkeypatch.setattr("backend.app.vision.scene_understanding.upsert_entity", lambda entity: entity.model_dump(mode="json"))
    result = understand_scene(SceneRequest(source_id="camera-empty"))
    assert result["counts"]["world_entities_upserted"] == 0
    assert "No objects, people or face locations" in result["summary"]


def test_scene_rejects_invalid_normalized_bbox():
    with pytest.raises(ValueError):
        SceneRequest(source_id="camera-1", objects=[
            {"label": "car", "bbox": {"x1": -0.1, "y1": 0, "x2": 0.5, "y2": 0.5}}
        ])



def test_scene_person_bbox_is_validated():
    with pytest.raises(ValueError):
        SceneRequest(source_id="camera-1", people=[
            {"bbox": {"x1": 0.8, "y1": 0.1, "x2": 0.2, "y2": 0.9}}
        ])


def test_scene_understanding_api_updates_world_entities():
    from fastapi.testclient import TestClient
    from backend.app.db.database import initialize_database
    from backend.app.db.migrations import initialize_platform_tables
    from backend.app.main import app

    initialize_database()
    initialize_platform_tables()
    response = TestClient(app).post("/api/vision/scene/understand", json={
        "source_id": "scene-api-test",
        "objects": [{
            "label": "chair", "confidence": 0.93,
            "bbox": {"x1": 0.1, "y1": 0.2, "x2": 0.5, "y2": 0.8}
        }]
    })
    assert response.status_code == 200
    result = response.json()
    assert result["counts"]["objects"] == 1
    assert result["counts"]["world_entities_upserted"] == 1
    assert result["entities"][0]["kind"] == "object"
