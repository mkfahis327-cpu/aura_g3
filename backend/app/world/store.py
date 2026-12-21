import json
from backend.app.db.database import get_connection
from backend.app.world.models import WorldEntity

def upsert_entity(entity: WorldEntity) -> dict:
    with get_connection() as conn:
        conn.execute("""INSERT INTO world_entities(id,label,kind,x,y,z,confidence,properties,observed_at)
        VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET label=excluded.label,kind=excluded.kind,
        x=excluded.x,y=excluded.y,z=excluded.z,confidence=excluded.confidence,
        properties=excluded.properties,observed_at=excluded.observed_at""",
        (entity.id,entity.label,entity.kind,entity.x,entity.y,entity.z,entity.confidence,
         json.dumps(entity.properties),entity.observed_at.isoformat()))
    return entity.model_dump(mode="json")

def list_entities() -> list[dict]:
    with get_connection() as conn:
        rows=conn.execute("SELECT * FROM world_entities ORDER BY observed_at DESC LIMIT 500").fetchall()
    return [{**dict(r),"properties":json.loads(r["properties"])} for r in rows]
