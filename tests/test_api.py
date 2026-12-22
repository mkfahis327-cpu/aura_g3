from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.db.database import initialize_database

def test_health_shape():
    initialize_database()
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["service"] == "AURA API"

def test_conversation_lifecycle():
    initialize_database()
    with TestClient(app) as client:
        created = client.post("/api/conversations")
        assert created.status_code == 200
        conversation_id = created.json()["id"]
        messages = client.get(f"/api/conversations/{conversation_id}/messages")
        assert messages.status_code == 200
        assert messages.json()["messages"] == []
        deleted = client.delete(f"/api/conversations/{conversation_id}")
        assert deleted.json()["deleted"] is True


def test_conversation_rename_and_title_generation():
    initialize_database()
    with TestClient(app) as client:
        created = client.post("/api/conversations")
        assert created.status_code == 200
        conversation_id = created.json()["id"]

        renamed = client.put(
            f"/api/conversations/{conversation_id}",
            json={"title": "AURA project planning"},
        )
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "AURA project planning"

        blank = client.put(
            f"/api/conversations/{conversation_id}",
            json={"title": "   "},
        )
        assert blank.status_code == 422

        missing = client.put(
            "/api/conversations/does-not-exist",
            json={"title": "Missing"},
        )
        assert missing.status_code == 404

        assert client.delete(f"/api/conversations/{conversation_id}").status_code == 200


def test_provider_catalog_and_blank_chat_validation():
    with TestClient(app) as client:
        providers = client.get("/api/providers/catalog")
        assert providers.status_code == 200
        assert "ollama" in providers.json()["providers"]
        assert "OPENAI_API_KEY" not in providers.text
        blank = client.post("/api/chat/stream", json={"message": "   "})
        assert blank.status_code == 422
