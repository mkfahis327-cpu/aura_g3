from fastapi.testclient import TestClient

from backend.app.db.database import initialize_database
from backend.app.main import app


def test_memory_settings_can_pause_and_resume_automatic_capture():
    initialize_database()
    with TestClient(app) as client:
        initial = client.get("/api/memories/settings")
        assert initial.status_code == 200
        assert initial.json()["automatic_memory_enabled"] is True

        paused = client.put("/api/memories/settings", json={"automatic_memory_enabled": False})
        assert paused.status_code == 200
        assert paused.json()["automatic_memory_enabled"] is False
        assert client.get("/api/memories/settings").json()["automatic_memory_enabled"] is False

        resumed = client.put("/api/memories/settings", json={"automatic_memory_enabled": True})
        assert resumed.status_code == 200
        assert resumed.json()["automatic_memory_enabled"] is True


def test_memory_list_can_filter_by_source():
    initialize_database()
    with TestClient(app) as client:
        created = client.post("/api/memories", json={
            "category": "fact",
            "key": "source_filter_test",
            "content": "A test memory for source filtering.",
            "source": "manual",
        })
        assert created.status_code == 201
        memory_id = created.json()["memory"]["id"]
        try:
            response = client.get("/api/memories", params={"source": "manual"})
            assert response.status_code == 200
            assert any(item["id"] == memory_id for item in response.json()["memories"])
            invalid = client.get("/api/memories", params={"source": "unknown"})
            assert invalid.status_code == 400
        finally:
            client.delete(f"/api/memories/{memory_id}")
