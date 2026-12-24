from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", env_prefix="AURA_", extra="ignore")
    ollama_url: str = "http://127.0.0.1:11434"
    default_model: str = "llama3.2:3b"
    database_path: str = "./data/aura.db"
    request_timeout: float = 90.0
    cors_origins: str = "http://127.0.0.1:8000,http://localhost:8000"
    voice_command_sleep: str = "jarvis sleep"
    voice_command_stop: str = "jarvis stop"
    voice_command_read_aloud: str = "jarvis read aloud"
    voice_command_stop_read: str = "jarvis stop read"

    @property
    def database_file(self) -> Path:
        path = Path(self.database_path)
        return path if path.is_absolute() else ROOT_DIR / path

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

@lru_cache
def get_settings() -> Settings:
    return Settings()
