import json
import uuid
from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from backend.app.core.config import get_settings
from backend.app.db.database import get_connection
from backend.app.services.ollama import OllamaService, OllamaError
from backend.app.core.identity import with_aura_identity
from backend.app.core.capabilities import get_runtime_capability_context
from backend.app.services.memory_retrieval import retrieve_relevant_memories, with_memory_context
from backend.app.services.memory_extraction import extract_and_store_memories
from backend.app.providers.manager import provider_manager
from backend.app.providers.base import AIRequest
from backend.app.services.titles import generate_conversation_title
from backend.app.services.context_budget import fit_context
from backend.app.services.intent import classify_intent

router = APIRouter(prefix="/api")
ollama = OllamaService()
_selected_model = get_settings().default_model


class MemoryCreateRequest(BaseModel):
    category: str = Field(pattern="^(preference|fact|project)$")
    key: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=10000)
    importance: int = Field(default=5, ge=1, le=10)
    confidence: float = Field(default=1.0, ge=0, le=1)
    source: str = Field(default="manual", pattern="^(manual|chat|system)$")

class MemorySettingsRequest(BaseModel):
    automatic_memory_enabled: bool

class MemoryUpdateRequest(BaseModel):
    category: str | None = Field(default=None, pattern="^(preference|fact|project)$")
    key: str | None = Field(default=None, min_length=1, max_length=120)
    content: str | None = Field(default=None, min_length=1, max_length=10000)
    importance: int | None = Field(default=None, ge=1, le=10)
    confidence: float | None = Field(default=None, ge=0, le=1)

@router.get("/memories")
def list_memories(category: str | None = None, source: str | None = None, limit: int = 200, offset: int = 0):
    if category is not None and category not in {"preference", "fact", "project"}:
        raise HTTPException(400, "Invalid memory category")
    if source is not None and source not in {"manual", "chat", "system"}:
        raise HTTPException(400, "Invalid memory source")
    limit, offset = min(max(limit, 1), 500), max(offset, 0)
    clauses, params = [], []
    if category:
        clauses.append("category=?")
        params.append(category)
    if source:
        clauses.append("source=?")
        params.append(source)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with get_connection() as conn:
        rows = conn.execute(f"SELECT * FROM memories{where} ORDER BY importance DESC, updated_at DESC LIMIT ? OFFSET ?", (*params, limit, offset)).fetchall()
        total = conn.execute(f"SELECT COUNT(*) FROM memories{where}", params).fetchone()[0]
    return {"memories": [dict(row) for row in rows], "total": total, "limit": limit, "offset": offset}

@router.get("/memories/search")
def search_memories(q: str, category: str | None = None, source: str | None = None, limit: int = 200):
    query = q.strip()
    if not query:
        raise HTTPException(422, "Search query must not be empty")
    if category is not None and category not in {"preference", "fact", "project"}:
        raise HTTPException(400, "Invalid memory category")
    if source is not None and source not in {"manual", "chat", "system"}:
        raise HTTPException(400, "Invalid memory source")
    pattern, limit = f"%{query}%", min(max(limit, 1), 500)
    clauses, params = ["(key LIKE ? OR content LIKE ?)"], [pattern, pattern]
    if category:
        clauses.append("category=?")
        params.append(category)
    if source:
        clauses.append("source=?")
        params.append(source)
    where = " AND ".join(clauses)
    with get_connection() as conn:
        rows = conn.execute(f"SELECT * FROM memories WHERE {where} ORDER BY importance DESC, updated_at DESC LIMIT ?", (*params, limit)).fetchall()
    return {"memories": [dict(row) for row in rows], "total": len(rows)}

@router.get("/memories/settings")
def get_memory_settings():
    with get_connection() as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key='automatic_memory_enabled'").fetchone()
    return {"automatic_memory_enabled": row["value"] == "true" if row else True}

@router.put("/memories/settings")
def update_memory_settings(body: MemorySettingsRequest):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO app_settings(key, value) VALUES ('automatic_memory_enabled', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            ("true" if body.automatic_memory_enabled else "false",),
        )
    return {"automatic_memory_enabled": body.automatic_memory_enabled}

@router.post("/memories", status_code=201)
def create_memory(body: MemoryCreateRequest):
    key, content = body.key.strip(), body.content.strip()
    if not key or not content:
        raise HTTPException(422, "Memory key and content must not be blank")
    with get_connection() as conn:
        cursor = conn.execute("INSERT INTO memories(category,key,content,importance,confidence,source) VALUES(?,?,?,?,?,?)", (body.category, key, content, body.importance, body.confidence, body.source))
        row = conn.execute("SELECT * FROM memories WHERE id=?", (cursor.lastrowid,)).fetchone()
    return {"memory": dict(row)}

@router.get("/memories/{memory_id}")
def get_memory(memory_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Memory not found")
    return {"memory": dict(row)}

@router.put("/memories/{memory_id}")
def update_memory(memory_id: int, body: MemoryUpdateRequest):
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise HTTPException(400, "No memory fields supplied")
    for field in ("key", "content"):
        if field in changes:
            changes[field] = changes[field].strip()
            if not changes[field]:
                raise HTTPException(422, f"Memory {field} must not be blank")
    assignments = ", ".join(f"{field}=?" for field in changes)
    with get_connection() as conn:
        cursor = conn.execute(f"UPDATE memories SET {assignments}, updated_at=CURRENT_TIMESTAMP WHERE id=?", (*changes.values(), memory_id))
        if cursor.rowcount == 0:
            raise HTTPException(404, "Memory not found")
        row = conn.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
    return {"memory": dict(row)}

@router.delete("/memories/{memory_id}")
def delete_memory(memory_id: int):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM memories WHERE id=?", (memory_id,))
    if cursor.rowcount == 0:
        raise HTTPException(404, "Memory not found")
    return {"deleted": True, "id": memory_id}

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)
    conversation_id: str = "main"
    model: str | None = None
    provider: str = Field(default="ollama", min_length=1, max_length=40)

    @field_validator("message")
    @classmethod
    def normalize_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be blank")
        return value

class SelectModelRequest(BaseModel):
    model: str = Field(min_length=1, max_length=200)

def ensure_conversation(conversation_id: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO conversations(id, title) VALUES (?, ?)",
            (conversation_id, "New conversation"),
        )

@router.post("/intent/classify")
def classify_message_intent(body: ChatRequest):
    return classify_intent(body.message)

@router.get("/providers/catalog")
def providers():
    """Return configured provider identifiers without exposing credentials."""
    return {"providers": provider_manager.available_names(), "default": "ollama"}

@router.get("/providers/availability")
async def provider_availability():
    return {"availability": await provider_manager.availability()}

@router.get("/models")
async def models():
    try:
        found = await ollama.list_models()
        return {"models": [{"name": m.get("name"), "size": m.get("size")} for m in found]}
    except Exception as exc:
        raise HTTPException(503, str(exc))

@router.get("/models/current")
async def current_model():
    return {"model": _selected_model}

@router.post("/models/select")
async def select_model(body: SelectModelRequest):
    global _selected_model
    try:
        names = [m.get("name") for m in await ollama.list_models()]
    except Exception as exc:
        raise HTTPException(503, str(exc))
    if body.model not in names:
        raise HTTPException(400, f"Model '{body.model}' is not installed in Ollama")
    _selected_model = body.model
    return {"model": _selected_model}

def make_conversation_title(message: str) -> str:
    """Create a readable, deterministic title from the first user message."""
    normalized = " ".join(message.split())
    if not normalized:
        return "New conversation"
    words = normalized.split(" ")
    title = " ".join(words[:9]).strip(" .,:;!?-")
    if len(words) > 9:
        title += "…"
    return title[:80] or "New conversation"


async def update_conversation_title_if_new(conversation_id: str, first_message: str, provider: str, model: str) -> None:
    """Generate a concise 3–6 word title with a deterministic fallback."""
    with get_connection() as conn:
        row = conn.execute("SELECT title FROM conversations WHERE id=?", (conversation_id,)).fetchone()
    if row is None or row["title"].strip().casefold() not in {"new conversation", "new chat"}:
        return
    title = await generate_conversation_title(first_message, provider=provider, model=model)
    with get_connection() as conn:
        conn.execute(
            "UPDATE conversations SET title=?, updated_at=CURRENT_TIMESTAMP "
            "WHERE id=? AND lower(title) IN ('new conversation', 'new chat')",
            (title, conversation_id),
        )


@router.put("/conversations/{conversation_id}")
def rename_conversation(conversation_id: str, body: dict):
    title = str(body.get("title", "")).strip()
    if not title:
        raise HTTPException(422, "Conversation title must not be blank")
    if len(title) > 120:
        raise HTTPException(422, "Conversation title must be 120 characters or fewer")
    with get_connection() as conn:
        cursor = conn.execute(
            "UPDATE conversations SET title=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (title, conversation_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(404, "Conversation not found")
    return {"id": conversation_id, "title": title}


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
async def chat(body: ChatRequest, background_tasks: BackgroundTasks):
    try:
        provider_manager.get(body.provider)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    ensure_conversation(body.conversation_id)
    with get_connection() as conn:
        history = conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 30",
            (body.conversation_id,),
        ).fetchall()
    messages = [{"role": row["role"], "content": row["content"]} for row in reversed(history)]
    messages.append({"role": "user", "content": body.message})
    save_message(body.conversation_id, "user", body.message)
    await update_conversation_title_if_new(body.conversation_id, body.message, body.provider, body.model or _selected_model)
    try:
        capabilities = await get_runtime_capability_context()
        memory_query = "\n".join(item["content"] for item in messages[-8:] if item["role"] == "user")
        memory_context = retrieve_relevant_memories(memory_query)
        prompt_messages = fit_context(with_memory_context(with_aura_identity(messages, capabilities), memory_context))
        answer = await provider_manager.generate(AIRequest(messages=prompt_messages, model=body.model or _selected_model), provider=body.provider)
    except Exception as exc:
        raise HTTPException(503, f"AI provider error: {exc}") from exc
    save_message(body.conversation_id, "assistant", answer)
    background_tasks.add_task(extract_and_store_memories, body.message, body.model or _selected_model, body.provider)
    return {"response": answer, "conversation_id": body.conversation_id, "model": body.model or _selected_model, "intent": classify_intent(body.message)}

@router.post("/chat/stream")
async def chat_stream(body: ChatRequest, background_tasks: BackgroundTasks):
    try:
        provider_manager.get(body.provider)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    ensure_conversation(body.conversation_id)
    with get_connection() as conn:
        history = conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 30",
            (body.conversation_id,),
        ).fetchall()
    messages = [{"role": row["role"], "content": row["content"]} for row in reversed(history)]
    messages.append({"role": "user", "content": body.message})
    save_message(body.conversation_id, "user", body.message)
    await update_conversation_title_if_new(body.conversation_id, body.message, body.provider, body.model or _selected_model)

    async def events():
        parts = []
        try:
            capabilities = await get_runtime_capability_context()
            memory_query = "\n".join(item["content"] for item in messages[-8:] if item["role"] == "user")
            memory_context = retrieve_relevant_memories(memory_query)
            prompt_messages = fit_context(with_memory_context(with_aura_identity(messages, capabilities), memory_context))
            async for token in provider_manager.stream(AIRequest(messages=prompt_messages, model=body.model or _selected_model), provider=body.provider):
                parts.append(token)
                yield f"data: {json.dumps({'token': token})}\n\n"
            answer = "".join(parts)
            save_message(body.conversation_id, "assistant", answer)
            background_tasks.add_task(extract_and_store_memories, body.message, body.model or _selected_model, body.provider)
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", background=background_tasks)
