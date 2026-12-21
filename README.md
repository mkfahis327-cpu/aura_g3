# AURA — Phase 1 Foundation

AURA is an AI-powered assistant foundation designed to grow into a system that can perceive its environment, reason, create virtual representations, and act through specialized agents and simulations.

This repository contains **Phase 1: the reliable local AI foundation**.

## Phase 1 scope
- FastAPI backend and health endpoint
- Ollama connection and model discovery/selection
- SQLite conversation and message persistence
- Chat API with normal and Server-Sent Events streaming responses
- Lightweight browser chat interface
- Environment-based configuration and basic tests

> Vision, voice, autonomous tools, multi-agent orchestration, Webots, robotics, and hardware control are later phases. They are not represented as completed features here.

## Requirements
- Python 3.10+
- Ollama installed and running (default: `http://127.0.0.1:11434`)
- A downloaded Ollama model, e.g. `ollama pull llama3.2:3b`

## Run on Windows
```powershell
git clone https://github.com/mkfahis327-cpu/aura_g3.git
cd aura_g3
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull llama3.2:3b
uvicorn backend.app.main:app --reload
```

Open http://127.0.0.1:8000. API docs: http://127.0.0.1:8000/docs.

## Run on Linux / WSL2
```bash
git clone https://github.com/mkfahis327-cpu/aura_g3.git
cd aura_g3
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
ollama pull llama3.2:3b
uvicorn backend.app.main:app --reload
```

## Configuration
Edit `.env`:
- `AURA_OLLAMA_URL`: Ollama base URL
- `AURA_DEFAULT_MODEL`: default model name
- `AURA_DATABASE_PATH`: SQLite database path
- `AURA_REQUEST_TIMEOUT`: model request timeout in seconds

## API
- `GET /health`
- `GET /api/models`
- `GET /api/models/current`
- `POST /api/models/select` with `{"model":"llama3.2:3b"}`
- `GET /api/conversations`
- `POST /api/conversations`
- `GET /api/conversations/{id}/messages`
- `DELETE /api/conversations/{id}`
- `POST /api/chat`
- `POST /api/chat/stream` (SSE)

## Tests
```bash
pytest -q
```

## Project layout
```
backend/app/
  core/config.py
  db/database.py
  services/ollama.py
  routers/
  main.py
frontend/
tests/
```

## Roadmap
- **Phase 1:** Stable local AI foundation (this repository milestone)
- **Phase 1.5:** Provider-independent AI architecture and simulation foundation
- **Phase 2+:** Voice, vision, agents, memory expansion, proactive monitoring, Webots, and device integrations

## License
MIT
