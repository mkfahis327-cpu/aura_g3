import json
import uuid
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from backend.app.core.config import get_settings
from backend.app.db.database import get_connection
from backend.app.services.ollama import OllamaService, OllamaError
from backend.app.core.identity import with_aura_identity
from backend.app.core.capabilities import get_runtime_capability_context

router = APIRouter(prefix="/api")
ollama = OllamaService()
_selected_model = get_settings().default_model

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)
    conversation_id: str = "main"
    model: str | None = None

class SelectModelRequest(BaseModel):
    model: str = Field(min_length=1, max_length=200)

def ensure_conversation(conversation_id: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO conversations(id, title) VALUES (?, ?)",
            (conversation_id, "New conversation"),
        )

@router.get("/models")
async def models():
    try:
        found = await ollama.list_models()
        return {"models": [{"name": m.get("name"), "size": m.get("size")} for m in found]}
    except OllamaError as exc:
        raise HTTPException(503, str(exc))

@router.get("/models/current")
async def current_model():
    return {"model": _selected_model}

@router.post("/models/select")
async def select_model(body: SelectModelRequest):
    global _selected_model
    try:
        names = [m.get("name") for m in await ollama.list_models()]
    except OllamaError as exc:
        raise HTTPException(503, str(exc))
    if body.model not in names:
        raise HTTPException(400, f"Model '{body.model}' is not installed in Ollama")
    _selected_model = body.model
    return {"model": _selected_model}

@router.get("/conversations")
def conversations():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, title, created_at, updated_at FROM conversations ORDER BY updated_at DESC"
        ).fetchall()
    return {"conversations": [dict(row) for row in rows]}

@router.post("/conversations")
def create_conversation():
    conversation_id = str(uuid.uuid4())
    with get_connection() as conn:
        conn.execute("INSERT INTO conversations(id, title) VALUES (?, ?)", (conversation_id, "New conversation"))
    return {"id": conversation_id, "title": "New conversation"}

@router.get("/conversations/{conversation_id}/messages")
def conversation_messages(conversation_id: str):
    with get_connection() as conn:
        exists = conn.execute("SELECT 1 FROM conversations WHERE id=?", (conversation_id,)).fetchone()
        if not exists:
            raise HTTPException(404, "Conversation not found")
        rows = conn.execute(
            "SELECT id, role, content, created_at FROM messages WHERE conversation_id=? ORDER BY id",
            (conversation_id,),
        ).fetchall()
    return {"messages": [dict(row) for row in rows]}

@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str):
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM conversations WHERE id=?", (conversation_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Conversation not found")
    return {"deleted": True}

def save_message(conversation_id: str, role: str, content: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO messages(conversation_id, role, content) VALUES (?, ?, ?)",
            (conversation_id, role, content),
        )
        conn.execute("UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?", (conversation_id,))

@router.post("/chat")
async def chat(body: ChatRequest):
    ensure_conversation(body.conversation_id)
    with get_connection() as conn:
        history = conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 30",
            (body.conversation_id,),
        ).fetchall()
    messages = [{"role": row["role"], "content": row["content"]} for row in reversed(history)]
    messages.append({"role": "user", "content": body.message})
    save_message(body.conversation_id, "user", body.message)
    try:
        capabilities = await get_runtime_capability_context()
        answer = await ollama.generate(with_aura_identity(messages, capabilities), body.model or _selected_model)
    except OllamaError as exc:
        raise HTTPException(503, f"AI provider error: {exc}")
    save_message(body.conversation_id, "assistant", answer)
    return {"response": answer, "conversation_id": body.conversation_id, "model": body.model or _selected_model}

@router.post("/chat/stream")
async def chat_stream(body: ChatRequest):
    ensure_conversation(body.conversation_id)
    with get_connection() as conn:
        history = conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 30",
            (body.conversation_id,),
        ).fetchall()
    messages = [{"role": row["role"], "content": row["content"]} for row in reversed(history)]
    messages.append({"role": "user", "content": body.message})
    save_message(body.conversation_id, "user", body.message)

    async def events():
        parts = []
        try:
            capabilities = await get_runtime_capability_context()
            async for token in ollama.stream(with_aura_identity(messages, capabilities), body.model or _selected_model):
                parts.append(token)
                yield f"data: {json.dumps({'token': token})}\n\n"
            answer = "".join(parts)
            save_message(body.conversation_id, "assistant", answer)
            yield f"data: {json.dumps({'done': True})}\n\n"
        except OllamaError as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
