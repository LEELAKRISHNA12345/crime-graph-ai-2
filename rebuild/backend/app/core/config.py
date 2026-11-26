"""
CrimeGraph AI Rebuild (Version 2)
Core Configuration module using pydantic-settings.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project root directories
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
REBUILD_DIR = BACKEND_DIR.parent
PROJECT_ROOT = REBUILD_DIR.parent
EVIDENCE_STORAGE_DIR = REBUILD_DIR / "data" / "evidence"


class Settings(BaseSettings):
    # Application Info
    APP_NAME: str = "CrimeGraph AI Rebuild"
    APP_VERSION: str = "2.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_PREFIX: str = "/api/v2"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    SECRET_KEY: str = "crimegraph-secret-key-rebuild-v2-replace-in-production"

    # Evidence Storage
    EVIDENCE_DIR: Path = EVIDENCE_STORAGE_DIR
    MAX_UPLOAD_SIZE_BYTES: int = 250 * 1024 * 1024  # 250MB

    # Supabase / PostgreSQL
    SUPABASE_URL: Optional[str] = None
    SUPABASE_ANON_KEY: Optional[str] = None
    SUPABASE_SERVICE_KEY: Optional[str] = None
    SUPABASE_DB_URL: Optional[str] = None
    LOCAL_DB_PATH: Path = REBUILD_DIR / "data" / "crimegraph_v2.db"

    # Neo4j Graph Database
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "crimegraph123"
    NEO4J_DATABASE: str = "neo4j"

    # AI & LLM Engine
    GOOGLE_API_KEY: Optional[str] = None
    LLM_PROVIDER: str = "gemini"
    LLM_MODEL: str = "gemini-2.5-flash"
    EMBEDDING_MODEL: str = "text-embedding-004"
    EMBEDDING_DIMENSIONS: int = 768

    model_config = SettingsConfigDict(
        env_file=(
            str(REBUILD_DIR / ".env"),
            str(PROJECT_ROOT / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )


def get_settings() -> Settings:
    os.makedirs(EVIDENCE_STORAGE_DIR, exist_ok=True)
    return Settings()
