from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    app_name: str = "Realtime Streaming RAG"
    log_level: str = "INFO"

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")

    redis_host: str = Field(default="redis", alias="REDIS_HOST")
    redis_port: int = Field(default=6379, alias="REDIS_PORT")
    redis_db: int = Field(default=0, alias="REDIS_DB")
    redis_queue_key: str = Field(default="rag:ingestion_queue", alias="REDIS_QUEUE_KEY")

    vector_db_path: str = Field(default="./data/chroma", alias="VECTOR_DB_PATH")
    vector_collection_name: str = Field(default="documents", alias="VECTOR_COLLECTION_NAME")
    embedding_dim: int = Field(default=384, alias="EMBEDDING_DIM")

    upload_dir: str = Field(default="./data/uploads", alias="UPLOAD_DIR")
    max_chunk_chars: int = Field(default=1000, alias="MAX_CHUNK_CHARS")
    chunk_overlap_chars: int = Field(default=150, alias="CHUNK_OVERLAP_CHARS")

    frontend_url: str = Field(default="http://localhost:5173", alias="FRONTEND_URL")
    backend_url: str = Field(default="http://localhost:8000", alias="BACKEND_URL")
    backend_ws_url: str = Field(default="ws://localhost:8000/query", alias="BACKEND_WS_URL")

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"

    def ensure_dirs(self) -> None:
        Path(self.vector_db_path).mkdir(parents=True, exist_ok=True)
        Path(self.upload_dir).mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
