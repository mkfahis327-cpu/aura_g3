from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from backend.app.core.config import get_settings
from backend.app.db.database import initialize_database
from backend.app.routers.api import router

settings = get_settings()
app = FastAPI(
    title="AURA AI",
    description="AURA Phase 1 — local AI assistant foundation",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

@app.on_event("startup")
def startup() -> None:
    initialize_database()

@app.get("/", include_in_schema=False)
def home():
    index = FRONTEND_DIR / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"name": "AURA AI", "phase": 1, "docs": "/docs"}

@app.get("/health")
async def health():
    from backend.app.services.ollama import OllamaService
    service = OllamaService()
    return {
        "status": "ok",
        "service": "AURA API",
        "ollama_available": await service.is_available(),
        "version": app.version,
    }
