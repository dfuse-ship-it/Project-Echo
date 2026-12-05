from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "PROJECT ECHO"
    ENVIRONMENT: str = "development"

    # Security
    JWT_SECRET_KEY: str = "echo-dev-secret-key-change-in-production-9f8a7b6c"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    # Database (PostgreSQL + pgvector recommended; defaults to local SQLite so app runs immediately)
    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'data' / 'project_echo.db').as_posix()}"

    # Gemini AI
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_EMBEDDING_MODEL: str = "text-embedding-004"
    EMBEDDING_DIMENSIONS: int = 768

    # Storage & Document Processing
    STORAGE_DIR: str = str(BASE_DIR / "storage")
    CHUNK_SIZE_TOKENS: int = 700
    CHUNK_OVERLAP_TOKENS: int = 100
    MAX_UPLOAD_SIZE_MB: int = 50

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    # Voice server transcription
    VOICE_SERVER_PROVIDER: str = "gemini"

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.lower().startswith("postgresql")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def gemini_configured(self) -> bool:
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
