from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_prefix="AURA_",
        extra="ignore",
    )

    ollama_url: str = "http://127.0.0.1:11434"
    default_model: str = "llama3.2:3b"
    database_path: str = "./data/aura.db"
    request_timeout: float = 90.0
    cors_origins: str = "http://127.0.0.1:8000,http://localhost:8000"
    voice_command_sleep: str = "jarvis sleep"
    voice_command_stop: str = "jarvis stop"
    voice_command_read_aloud: str = "jarvis read aloud"

    # Vision defaults are CPU-friendly and do not initialize cameras or models.
    vision_capture_width: int = Field(default=640, ge=160, le=4096)
    vision_capture_height: int = Field(default=480, ge=120, le=2160)
    vision_target_fps: int = Field(default=15, ge=1, le=60)
    vision_inference_interval_ms: int = Field(default=200, ge=0, le=10000)
    vision_max_queue_size: int = Field(default=2, ge=1, le=32)
    vision_max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    vision_video_frame_interval_ms: int = Field(default=1000, ge=100, le=60000)
    vision_video_max_frames: int = Field(default=30, ge=1, le=300)
    vision_model_dir: str = "./models/vision"
    vision_detector_model: str = ""
    vision_detector_labels: str = ""
    vision_detector_input_size: int = Field(default=640, ge=320, le=1280)
    vision_detector_confidence: float = Field(default=0.25, ge=0.01, le=0.99)
    vision_detector_iou: float = Field(default=0.45, ge=0.05, le=0.95)
    vision_detector_max_detections: int = Field(default=100, ge=1, le=1000)
    vision_allowed_sources: str = "upload,usb_camera,ip_camera,android_camera,simulation"

    @property
    def database_file(self) -> Path:
        path = Path(self.database_path)
        return path if path.is_absolute() else ROOT_DIR / path

    @property
    def vision_model_directory(self) -> Path:
        path = Path(self.vision_model_dir)
        return path if path.is_absolute() else ROOT_DIR / path

    @property
    def vision_detector_model_path(self) -> Path | None:
        configured = self.vision_detector_model.strip()
        if not configured:
            return None
        path = Path(configured)
        return path if path.is_absolute() else ROOT_DIR / path

    @property
    def vision_detector_labels_path(self) -> Path | None:
        configured = self.vision_detector_labels.strip()
        if not configured:
            return None
        path = Path(configured)
        return path if path.is_absolute() else ROOT_DIR / path

    @property
    def vision_source_types(self) -> list[str]:
        return [item.strip() for item in self.vision_allowed_sources.split(",") if item.strip()]

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
