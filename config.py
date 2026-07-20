"""
config.py - Central configuration for AI Customer Support Assistant.

All settings are loaded from environment variables (with sensible defaults).
Copy .env.example to .env and fill in your values.
"""

import os
from functools import lru_cache
from typing import List, Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ─── App ──────────────────────────────────────────────────────────────────
    APP_NAME: str = "AI Customer Support Assistant"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = "Production-quality AI-powered customer support bot"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"  # development | staging | production

    # ─── API Server ───────────────────────────────────────────────────────────
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    API_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: List[str] = ["http://localhost:8501", "http://localhost:3000"]

    # ─── Security / Auth ──────────────────────────────────────────────────────
    SECRET_KEY: str = "CHANGE-THIS-IN-PRODUCTION-use-openssl-rand-hex-32"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Default admin credentials (change on first run!)
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123"
    ADMIN_EMAIL: str = "admin@example.com"

    # ─── Database ─────────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./data/support_bot.db"

    # ─── LLM ──────────────────────────────────────────────────────────────────
    OPENAI_API_KEY: str = "sk-your-openai-api-key"
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"  # Override for Ollama, etc.
    LLM_MODEL: str = "gpt-3.5-turbo"
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 1024
    LLM_STREAMING: bool = True

    # ─── Embeddings ───────────────────────────────────────────────────────────
    # "sentence_transformers" (local, free) or "openai"
    EMBEDDING_PROVIDER: str = "sentence_transformers"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"  # Used for sentence_transformers
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-ada-002"  # Used when provider=openai

    # ─── ChromaDB ─────────────────────────────────────────────────────────────
    CHROMA_PERSIST_DIR: str = "./data/chroma_db"
    CHROMA_COLLECTION_NAME: str = "support_documents"

    # ─── RAG Pipeline ─────────────────────────────────────────────────────────
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    TOP_K_RESULTS: int = 5
    SIMILARITY_THRESHOLD: float = 0.3  # Min score to include a source
    MAX_CONTEXT_DOCS: int = 4          # Max docs sent to LLM

    # ─── File Uploads ─────────────────────────────────────────────────────────
    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE_MB: int = 50
    ALLOWED_EXTENSIONS: List[str] = ["pdf", "docx", "txt", "md"]

    # ─── Logging ──────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "./logs/app.log"
    LOG_MAX_BYTES: int = 10_485_760   # 10 MB
    LOG_BACKUP_COUNT: int = 5

    # ─── Analytics ────────────────────────────────────────────────────────────
    ANALYTICS_RETENTION_DAYS: int = 90

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Return a cached singleton Settings instance."""
    return Settings()


# Module-level shortcut for convenience
settings: Settings = get_settings()
