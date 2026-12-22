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
- The current implementation provides explicit CRUD and search. It does not yet automatically extract new memories from chat or inject retrieved memories into the model prompt; those are separate memory-intelligence tasks.
