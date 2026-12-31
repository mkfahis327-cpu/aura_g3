from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.core.config import get_settings
from backend.app.db.database import initialize_database
from backend.app.db.migrations import initialize_platform_tables
from backend.app.routers.api import router
from backend.app.routers.platform import router as platform_router
from backend.app.security_scanner.router import router as security_router, initialize_security_scanner


settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    initialize_platform_tables()
    initialize_security_scanner()
    yield


app = FastAPI(
    title="AURA AI",
    description="Autonomous Understanding, Reasoning and Action",
    version="0.8.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization", "X-AURA-Device-Token"],
)
app.include_router(router)
app.include_router(platform_router)
app.include_router(security_router)

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
REACT_FRONTEND_DIR = FRONTEND_DIR / "react-dist"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
if REACT_FRONTEND_DIR.exists():
    app.mount("/ui", StaticFiles(directory=REACT_FRONTEND_DIR, html=True), name="react-ui")


@app.get("/", include_in_schema=False)
def home():
    react_index = REACT_FRONTEND_DIR / "index.html"
    if react_index.exists():
        return FileResponse(react_index)
    index = FRONTEND_DIR / "index.html"
    return FileResponse(index) if index.exists() else {"name": "AURA AI", "docs": "/docs"}


@app.get("/health")
async def health():
    from backend.app.services.ollama import OllamaService

    return {
        "status": "ok",
        "service": "AURA API",
        "ollama_available": await OllamaService().is_available(),
        "version": app.version,
    }
