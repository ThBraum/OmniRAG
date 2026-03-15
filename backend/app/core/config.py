from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "OmniRAG API"
    debug: bool = False
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db: str = "omnirag"
    upload_dir: str = str(Path(__file__).resolve().parents[2] / "data" / "uploads")
    chunk_size: int = 800
    chunk_overlap: int = 120
    embedding_provider: str = "mock"
    embedding_dimension: int = 64
    embedding_api_url: str = "https://api.openai.com/v1/embeddings"
    embedding_model: str = "text-embedding-3-small"
    embedding_api_key: str | None = None
    llm_provider: str = "mock"
    llm_api_url: str = "https://api.openai.com/v1/chat/completions"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str | None = None
    llm_num_ctx: int = 1024
    llm_num_predict: int = 220
    llm_timeout_seconds: float = 30.0
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    # Parse allowed_origins se for string
    if isinstance(settings.allowed_origins, str):
        settings.allowed_origins = [
            origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()
        ]
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    return settings
