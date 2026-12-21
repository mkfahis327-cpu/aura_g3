from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.db.database import initialize_database
from backend.app.db.migrations import initialize_platform_tables

def setup_module():
    initialize_database()
    initialize_platform_tables()

def test_capabilities_endpoint():
    response=TestClient(app).get("/api/system/capabilities")
    assert response.status_code==200
    assert "8" in response.json()["phases"]

def test_agents_endpoint():
    response=TestClient(app).get("/api/agents")
    assert response.status_code==200
    assert {a["name"] for a in response.json()["agents"]} >= {"planner","coordinator"}

def test_agent_plan_requires_approval():
    response=TestClient(app).post("/api/agents/plan",json={"goal":"Build a robot"})
    assert response.status_code==200
    assert response.json()["steps"][-1]["status"]=="blocked_until_approval"

def test_world_entity_roundtrip():
    client=TestClient(app)
    item={"id":"test-camera-entity","label":"Test object","kind":"object","x":1,"y":2,"z":3}
    assert client.post("/api/world/entities",json=item).status_code==200
    result=client.get("/api/world/entities").json()
    assert any(x["id"]=="test-camera-entity" for x in result["entities"])

def test_provider_config_does_not_expose_keys():
    result=TestClient(app).get("/api/providers").json()
    assert "secrets" in result
    assert all(isinstance(v,bool) for v in result["secrets"].values())
