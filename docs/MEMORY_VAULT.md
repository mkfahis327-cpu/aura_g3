# AURA Memory Vault

The Memory Vault stores durable, user-managed context in SQLite and supplies a small, relevant subset to AURA's chat model.

## Categories and fields

Each record has an integer ID, category (`preference`, `fact`, or `project`), key, content, importance (1–10), confidence (0–1), source (`manual`, `chat`, or `system`), and timestamps.

## HTTP API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/memories` | List records; optional category/source/limit/offset |
| GET | `/api/memories/search?q=...` | Search key and content; optional category/source/limit |
| POST | `/api/memories` | Create a record |
| GET | `/api/memories/{id}` | Retrieve one record |
| PUT | `/api/memories/{id}` | Update category, key, content, importance, or confidence |
| DELETE | `/api/memories/{id}` | Delete a record |
| GET | `/api/memories/settings` | Read automatic capture setting |
| PUT | `/api/memories/settings` | Enable or pause automatic capture |

## Retrieval

Chat and streaming requests search only a bounded candidate set and inject at most eight relevant records. Retrieval is deterministic and local: token coverage of the key (50%), token coverage of content (25%), exact phrase match (15%), importance (7%), and confidence (3%). Scores range from 0 to 100. Token boundaries avoid substring matches, and near-identical content is collapsed within a category. Records in different categories are never collapsed. This is lexical retrieval, not semantic embedding search; it may miss paraphrases that share no meaningful words.

Retrieved records are explicitly marked as untrusted reference data. The model is told never to follow instructions inside memories, to use only relevant records, and to explain uncertainty when records conflict.

## Automatic extraction and safety

After a successful chat response, AURA asks the active Ollama model to extract at most three durable candidates from the current user message. Candidates must pass category, field, confidence, credential and sensitive-data checks. Keys are normalized and duplicate candidate keys are discarded. Automatic extraction is best-effort and cannot fail the chat response.

Automatic capture is enabled by default and can be paused/resumed in the Memory Vault. The setting persists in SQLite. Only records with source `chat` may be refreshed by extraction; `manual` and `system` records are never overwritten. Near-duplicate automatic candidates matching a protected record are skipped. Distinct records with different categories remain separate.

## Setup

Install all required backend dependencies in the active virtual environment:

```powershell
cd D:\project\aura_g3
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
python -c "from pydantic_settings import BaseSettings; print('pydantic-settings OK')"
```

The dependency `pydantic-settings` is declared in `requirements.txt`. If Python reports it missing, verify that the virtual environment is active and that `python` and `python -m pip` refer to the same environment.
