# AURA React Workspace

This is the React/Vite adaptation of the reference AURA UI. It is kept separate from the existing static frontend source so the original UI remains available as a fallback.

## Requirements

- Node.js 20.19+ (Node 24 is supported)
- npm
- AURA FastAPI backend running at http://127.0.0.1:8000

## Development

From the repository root:

```powershell
cd frontend-react
npm install
npm run dev
```

Open http://127.0.0.1:5173. Vite proxies `/api` and `/health` to the FastAPI backend.

In another terminal, start FastAPI from the repository root:

```powershell
python -m uvicorn backend.app.main:app --reload
```

## Production build

```powershell
cd frontend-react
npm install
npm run build
```

Vite writes the production bundle to `frontend/react-dist`. Restart FastAPI and open http://127.0.0.1:8000. When the build exists, FastAPI serves the React app at `/` and its assets at `/ui/`. If no build exists, the original static frontend remains the fallback.

## API compatibility

The adapter uses the current FastAPI response contracts:
- Health status: `ok`
- Conversation list: `{ "conversations": [...] }`
- Conversation creation: backend-generated ID
- Model selection: request field `model`, response field `model`
- Chat streaming: Server-Sent Events with JSON `token`, `done`, and `error` fields

The reference UI's hard-coded LAN address and newline-delimited JSON stream parser were removed.

## Known backend gap

The current `backend/app/routers/api.py` does not expose memory CRUD/search endpoints. The Memory Vault UI reports this explicitly rather than pretending that records were saved. Add and test those backend endpoints before enabling persistent Memory Vault operations.
