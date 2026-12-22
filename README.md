# AURA — Autonomous Understanding, Reasoning and Action

AURA is a local-first AI system intended to perceive its environment, reason over context, maintain a virtual representation of the world, and coordinate actions through permission-controlled agents.

## Repository milestone: Phases 1–8 foundation

This repository contains a working Phase 1 chat foundation plus extensible platform foundations for the eight-phase, 128-step roadmap. **It is not a claim that every optional model, camera, microphone, Webots world, Android app or hardware device has been integrated and tested.** See [the detailed roadmap and implementation status](docs/ROADMAP_PHASES_1_TO_8.md).

### Current capabilities
- FastAPI API, SQLite conversation persistence, Ollama chat and SSE streaming.
- Provider interface/manager with Ollama and configured OpenAI-compatible cloud providers. Cloud calls are explicit; no automatic cloud billing.
- Optional local speech-to-text (faster-whisper) and text-to-speech (pyttsx3) endpoints.
- Image upload validation and optional OpenCV image metadata inspection.
- Persistent 3D world-entity records with coordinates, confidence, properties and timestamps.
- Webots integration status boundary, specialist agent registry and approval-gated planning.
- Android/device event ingestion, optional shared token, audit log and Docker baseline.

## Repository comparison

The separate [AURA reference repository](https://github.com/fahismkvakeri-cpu/AURA) was reviewed against this implementation. The primary aura_g3 backend and platform foundations remain authoritative; the reference React/Vite ui_update is a candidate for controlled frontend migration, not a drop-in replacement. See [the comparison and integration decisions](docs/REFERENCE_REPOSITORY_REVIEW.md).

## Windows 11 setup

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

Open http://127.0.0.1:8000 and API docs at http://127.0.0.1:8000/docs.

## WSL2 / Linux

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

## Optional components
Install only what you need:
- Voice: `pip install faster-whisper pyttsx3`
- Vision metadata: `pip install opencv-python`
- Webots: install Webots separately and implement/configure its controller bridge.

## Tests

```bash
pytest -q
```

## API highlights
- `/health`, `/docs`
- `/api/chat`, `/api/chat/stream`
- `/api/models`, `/api/providers`, `/api/providers/generate`
- `/api/voice/transcribe`, `/api/voice/speak`
- `/api/vision/inspect`
- `/api/world/entities`, `/api/simulation/status`
- `/api/agents`, `/api/agents/plan`
- `/api/android/events`, `/api/audit`, `/api/system/capabilities`

## Security
Read [docs/SECURITY.md](docs/SECURITY.md). Never commit real API keys. The agent baseline proposes plans but does not run arbitrary commands or control physical actuators. Do not expose the development server publicly without authentication, HTTPS and firewall controls.
