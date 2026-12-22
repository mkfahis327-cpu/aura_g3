from fastapi.testclient import TestClient

from backend.app.db.database import initialize_database
from backend.app.main import app


def test_memory_vault_crud_and_search():
    initialize_database()
    with TestClient(app) as client:
        created = client.post("/api/memories", json={
            "category": "project",
            "key": "memory_vault_test",
            "content": "AURA stores durable project context in SQLite.",
            "importance": 8,
            "confidence": 0.95,
            "source": "manual",
        })
        assert created.status_code == 201
        memory = created.json()["memory"]
        memory_id = memory["id"]
        assert memory["category"] == "project"

        try:
            listed = client.get("/api/memories", params={"category": "project"})
            assert listed.status_code == 200
            assert any(item["id"] == memory_id for item in listed.json()["memories"])

            found = client.get("/api/memories/search", params={"q": "durable project", "category": "project"})
            assert found.status_code == 200
            assert any(item["id"] == memory_id for item in found.json()["memories"])

            updated = client.put(f"/api/memories/{memory_id}", json={
                "key": "memory_vault_updated",
                "importance": 9,
            })
            assert updated.status_code == 200
            assert updated.json()["memory"]["key"] == "memory_vault_updated"
            assert updated.json()["memory"]["importance"] == 9

            fetched = client.get(f"/api/memories/{memory_id}")
            assert fetched.status_code == 200
            assert fetched.json()["memory"]["id"] == memory_id
        finally:
            deleted = client.delete(f"/api/memories/{memory_id}")
            assert deleted.status_code == 200
            assert deleted.json()["deleted"] is True

        assert client.get(f"/api/memories/{memory_id}").status_code == 404


def test_memory_vault_rejects_invalid_category_and_blank_search():
    initialize_database()
    with TestClient(app) as client:
        invalid = client.post("/api/memories", json={
            "category": "unknown",
            "key": "bad",
            "content": "invalid category",
        })
        assert invalid.status_code == 422
        assert client.get("/api/memories/search", params={"q": " "}).status_code == 422
