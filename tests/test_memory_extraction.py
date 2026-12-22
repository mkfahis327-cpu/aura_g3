import asyncio
import json

from backend.app.db.database import get_connection, initialize_database
from backend.app.services.memory_extraction import (
    extract_and_store_memories,
    parse_memory_candidates,
)


def test_parser_accepts_only_valid_durable_candidates():
    raw = json.dumps({"memories": [
        {"category": "preference", "key": "response_style", "content": "Prefers concise technical explanations.", "importance": 7, "confidence": 0.95},
        {"category": "invalid", "key": "bad", "content": "No", "importance": 5, "confidence": 0.9},
        {"category": "fact", "key": "weak", "content": "Uncertain fact", "importance": 5, "confidence": 0.2},
        {"category": "fact", "key": "api_key", "content": "api_key=secret-value", "importance": 9, "confidence": 1.0},
    ]})
    result = parse_memory_candidates(raw)
    assert len(result) == 1
    assert result[0]["key"] == "response_style"


def test_parser_rejects_malformed_output():
    assert parse_memory_candidates("not json") == []
    assert parse_memory_candidates(json.dumps({"memories": "invalid"})) == []


def test_extraction_stores_chat_memory_and_preserves_manual(monkeypatch):
    initialize_database()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO memories(category,key,content,importance,confidence,source) VALUES(?,?,?,?,?,?)",
            ("project", "aura_stack", "Manually curated stack.", 10, 1.0, "manual"),
        )

    async def fake_generate(self, messages, model=None):
        return json.dumps({"memories": [
            {"category": "project", "key": "aura_stack", "content": "AURA uses FastAPI and SQLite.", "importance": 8, "confidence": 0.95},
            {"category": "preference", "key": "technical_answers", "content": "Prefers concise technical answers.", "importance": 7, "confidence": 0.9},
        ]})

    monkeypatch.setattr("backend.app.services.memory_extraction.OllamaService.generate", fake_generate)
    try:
        saved = asyncio.run(extract_and_store_memories(
            "For my AURA project, I consistently use FastAPI and SQLite. I prefer concise technical answers."
        ))
        assert len(saved) == 1
        assert saved[0]["key"] == "technical_answers"
        with get_connection() as conn:
            manual = conn.execute("SELECT content, source FROM memories WHERE key='aura_stack'").fetchone()
            automatic = conn.execute("SELECT source FROM memories WHERE key='technical_answers'").fetchone()
        assert manual["content"] == "Manually curated stack."
        assert manual["source"] == "manual"
        assert automatic["source"] == "chat"
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM memories WHERE key IN ('aura_stack','technical_answers')")


def test_extraction_skips_credential_like_input(monkeypatch):
    called = {"value": False}

    async def fake_generate(self, messages, model=None):
        called["value"] = True
        return '{"memories":[]}'

    monkeypatch.setattr("backend.app.services.memory_extraction.OllamaService.generate", fake_generate)
    result = asyncio.run(extract_and_store_memories("My API key: sk-abcdefghijklmnopqrstuvwxyz123456"))
    assert result == []
    assert called["value"] is False
