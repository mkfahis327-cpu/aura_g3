import json
from backend.app.db.database import get_connection

def record_event(event_type: str, detail: dict | None = None) -> None:
    with get_connection() as conn:
        conn.execute("INSERT INTO audit_events(event_type,detail) VALUES(?,?)",
                     (event_type,json.dumps(detail or {}, ensure_ascii=False)))

def recent_events(limit: int = 50) -> list[dict]:
    with get_connection() as conn:
        rows=conn.execute("SELECT id,event_type,detail,created_at FROM audit_events ORDER BY id DESC LIMIT ?",
                          (max(1,min(limit,200)),)).fetchall()
    return [{**dict(r),"detail":json.loads(r["detail"])} for r in rows]
