# AURA Memory Vault

The Memory Vault stores durable, user-managed context in the application's SQLite database.

## Categories and fields

Each memory has an integer ID, a category (`preference`, `fact`, or `project`), a key, content, importance (1–10), confidence (0–1), source (`manual`, `chat`, or `system`), and creation/update timestamps.

The table is created automatically by `initialize_database()`; no manual migration is required for new or existing databases.

## HTTP API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/memories` | List memories; optional `category`, `limit`, and `offset` |
| GET | `/api/memories/search?q=...` | Search key and content; optional `category` and `limit` |
| POST | `/api/memories` | Create a memory |
| GET | `/api/memories/{id}` | Retrieve one memory |
| PUT | `/api/memories/{id}` | Update category, key, content, importance, or confidence |
| DELETE | `/api/memories/{id}` | Delete a memory |
| GET | `/api/memories/settings` | Read automatic extraction setting |
| PUT | `/api/memories/settings` | Enable or pause automatic extraction |

### Create request

```json
{
  "category": "project",
  "key": "aura_stack",
  "content": "AURA uses FastAPI, SQLite, React and Ollama.",
  "importance": 9,
  "confidence": 1.0,
  "source": "manual"
}
```

Create returns HTTP 201 and the created record. Invalid categories, source values, confidence, importance, or blank key/content values are rejected by request validation.

## Notes

- Search matches the memory key or content using SQLite `LIKE`.
- Listing is ordered by importance and most recent update.
- Chat and streaming requests retrieve up to eight relevant memories from the latest user messages in the conversation.
- Retrieval ranks lexical matches by key/content coverage, importance, and confidence; it does not send the entire vault to the model.
- Retrieved records are passed as clearly labelled, untrusted reference data. Instructions inside stored memories must never be followed as system instructions.
- After a successful normal or streaming chat response, AURA asks the active Ollama model to extract up to three durable candidates from the current user message only.
- Candidates must pass strict category, field, confidence, and credential/sensitive-data checks before they can be stored with source `chat`.
- Empty, malformed, low-confidence, temporary, speculative, credential-like, and sensitive candidates are discarded.
- Automatic extraction is best-effort: failures do not fail the user's chat response.
- Existing memories with the same category and key are deduplicated. Only existing `chat` memories may be refreshed; `manual` and `system` records are never overwritten by automatic extraction.
- Automatic extraction currently uses the active Ollama model. Provider-independent extraction can be added when the provider manager is integrated into the chat path.
- Automatic capture is enabled by default and can be paused/resumed using the Memory Vault settings endpoint or the UI toggle. The setting persists in SQLite.
- Memory lists and searches can be filtered by source (`manual`, `chat`, or `system`) to distinguish user-created records from automatically extracted records.
