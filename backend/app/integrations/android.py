import json
from backend.app.db.database import get_connection

def record_device_event(device_id: str, event_type: str, payload: dict) -> dict:
    with get_connection() as conn:
        cur=conn.execute("INSERT INTO device_events(device_id,event_type,payload) VALUES(?,?,?)",
                         (device_id,event_type,json.dumps(payload,ensure_ascii=False)))
        row=conn.execute("SELECT created_at FROM device_events WHERE id=?",(cur.lastrowid,)).fetchone()
    return {"id":cur.lastrowid,"device_id":device_id,"event_type":event_type,"created_at":row["created_at"]}
