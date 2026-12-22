import asyncio
import json

from backend.app.db.database import get_connection, initialize_database
from backend.app.services.memory_extraction import (
    extract_and_store_memories,
    parse_memory_candidates,
)
from backend.app.services.memory_retrieval import retrieve_relevant_memories


def test_retrieval_scores_key_matches_above_content_only_matches():
    initialize_database()
    with get_connection() as conn:
        key_id = conn.execute(
            "INSERT INTO memories(category,key,content,importance,confidence,source) VALUES(?,?,?,?,?,?)",
            ("project", "aura_webots_simulation", "A virtual environment is used.", 5, 0.8, "manual"),
        ).lastrowid
        body_id = conn.execute(
            "INSERT INTO memories(category,key,content,importance,confidence,source) VALUES(?,?,?,?,?,?)",
            ("fact", "simulation_notes", "AURA Webots simulation uses a virtual environment.", 5, 0.8, "manual"),
        ).lastrowid
    try:
        results = retrieve_relevant_memories("AURA Webots simulation", limit=8)
        by_id = {item["id"]: item for item in results}
        assert key_id in by_id and body_id in by_id
        assert by_id[key_id]["relevance_score"] > by_id[body_id]["relevance_score"]
        assert 0 <= by_id[key_id]["relevance_score"] <= 100
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM memories WHERE id IN (?,?)", (key_id, body_id))


def test_retrieval_collapses_duplicate_content_only_within_same_category():
    initialize_database()
    duplicate_text = "AURA uses FastAPI with SQLite for its local backend."
    with get_connection() as conn:
        first = conn.execute(
            "INSERT INTO memories(category,key,content,importance,confidence,source) VALUES(?,?,?,?,?,?)",
            ("project", "aura_backend_one", duplicate_text, 6, 0.8, "manual"),
        ).lastrowid
        second = conn.execute(
            "INSERT INTO memories(category,key,content,importance,confidence,source) VALUES(?,?,?,?,?,?)",
            ("project", "aura_backend_two", duplicate_text, 9, 0.9, "manual"),
        ).lastrowid
        other_category = conn.execute(
            "INSERT INTO memories(category,key,content,importance,confidence,source) VALUES(?,?,?,?,?,?)",
            ("fact", "backend_fact", duplicate_text, 7, 0.8, "manual"),
        ).lastrowid
    try:
        results = retrieve_relevant_memories("AURA FastAPI SQLite backend", limit=20)
        ids = [item["id"] for item in results]
        assert not (first in ids and second in ids)
        assert other_category in ids
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM memories WHERE id IN (?,?,?)", (first, second, other_category))


def test_candidate_parser_normalizes_and_deduplicates_keys():
    raw = json.dumps({"memories": [
        {"category": "fact", "key": "Laptop Model", "content": "Uses a development laptop.", "importance": 6, "confidence": 0.9},
        {"category": "fact", "key": "laptop-model", "content": "Duplicate key candidate.", "importance": 6, "confidence": 0.9},
    ]})
    parsed = parse_memory_candidates(raw)
    assert len(parsed) == 1
    assert parsed[0]["key"] == "laptop_model"


def test_extraction_does_not_duplicate_near_identical_manual_memory(monkeypatch):
    initialize_database()
    original = "AURA backend uses FastAPI and SQLite for local persistence."
    with get_connection() as conn:
        memory_id = conn.execute(
            "INSERT INTO memories(category,key,content,importance,confidence,source) VALUES(?,?,?,?,?,?)",
            ("project", "aura_backend_manual", original, 9, 1.0, "manual"),
        ).lastrowid

    async def fake_generate(self, messages, model=None):
        return json.dumps({"memories": [{
            "category": "project",
            "key": "aura_backend_automatic",
            "content": original,
            "importance": 8,
            "confidence": 0.95,
        }]})

    monkeypatch.setattr("backend.app.services.memory_extraction.OllamaService.generate", fake_generate)
    try:
        saved = asyncio.run(extract_and_store_memories(
            "For this long-running AURA project, the backend uses FastAPI and SQLite for local persistence."
        ))
        assert saved == []
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id, source FROM memories WHERE category='project' AND content=?",
                (original,),
            ).fetchall()
        assert len(rows) == 1
        assert rows[0]["id"] == memory_id
        assert rows[0]["source"] == "manual"
    finally:
        with get_connection() as conn:
            conn.execute("DELETE FROM memories WHERE id=?", (memory_id,))
