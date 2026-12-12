from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ResearchIQ"
    app_env: str = "development"
    require_auth: bool = False
    supabase_url: str = ""
    database_url: str = ""
    storage_backend: Literal["database"] = "database"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    embedding_provider: Literal["gemini", "local"] = "gemini"
    gemini_embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768
    data_dir: str = "data"
    max_upload_size_mb: int = 25
    tesseract_cmd: str = ""
    tesseract_lang: str = "eng"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def auth_is_required(self) -> bool:
        return (
            self.require_auth
            or bool(self.supabase_url)
            or self.app_env.lower() in {"production", "prod"}
        )

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
BASE_DIR = Path(__file__).resolve().parent.parent
if settings.data_dir.lower().startswith(("postgres://", "postgresql://")):
    raise ValueError(
        "DATA_DIR must be a filesystem path; configure database connections with DATABASE_URL."
    )
DATA_DIR = (BASE_DIR / settings.data_dir).resolve()
