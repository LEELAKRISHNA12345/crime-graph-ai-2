"""
Application configuration using pydantic-settings.

Loads environment variables from .env file and provides typed,
validated configuration for all CrimeGraph AI components.
"""

from __future__ import annotations

import logging
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Supabase ──────────────────────────────────────────────────────────
    SUPABASE_URL: str
    SUPABASE_ANON_KEY: str
    SUPABASE_SERVICE_KEY: str = ""
    SUPABASE_DB_URL: str = ""

    # ── AI / LLM ─────────────────────────────────────────────────────────
    GOOGLE_API_KEY: str
    LLM_PROVIDER: str = "gemini"
    LLM_MODEL: str = "gemini-3.5-flash"
    EMBEDDING_MODEL: str = "gemini-embedding-001"
    EMBEDDING_DIMENSIONS: int = 768

    # ── Application ───────────────────────────────────────────────────────
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # ── Derived helpers ───────────────────────────────────────────────────

    @property
    def is_production(self) -> bool:
        """Return True when running in production."""
        return self.APP_ENV.lower() == "production"

    @property
    def log_level_int(self) -> int:
        """Return the numeric log level."""
        return getattr(logging, self.LOG_LEVEL.upper(), logging.INFO)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return a cached singleton of application settings.

    The result is cached so that environment / .env parsing happens only once
    per process lifetime.  Call ``get_settings.cache_clear()`` if you need to
    force a reload (e.g. in tests).
    """
    settings = Settings()  # type: ignore[call-arg]
    logger.info(
        "Settings loaded  env=%s  debug=%s  llm=%s/%s",
        settings.APP_ENV,
        settings.APP_DEBUG,
        settings.LLM_PROVIDER,
        settings.LLM_MODEL,
    )
    return settings
