"""
Database connection helpers.

Provides factory functions for the three connection styles used across
the application:

* **Supabase client** – high-level Python SDK for CRUD & auth.
* **asyncpg pool** – async connection pool for raw SQL / pgvector queries.
* **psycopg2 connection** – synchronous connection for migrations & DDL.
"""

from __future__ import annotations

import logging
from typing import Optional

import asyncpg
import psycopg2
from supabase import create_client, Client as SupabaseClient

from src.config import get_settings

logger = logging.getLogger(__name__)

# ── Module-level singletons ───────────────────────────────────────────────

_supabase_client: Optional[SupabaseClient] = None
_asyncpg_pool: Optional[asyncpg.Pool] = None


# ── Supabase client ──────────────────────────────────────────────────────


def get_supabase_client() -> SupabaseClient:
    """
    Return a Supabase client singleton.

    Uses ``SUPABASE_SERVICE_KEY`` when available (server-side operations),
    falling back to ``SUPABASE_ANON_KEY``.
    """
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client

    settings = get_settings()
    key = settings.SUPABASE_SERVICE_KEY or settings.SUPABASE_ANON_KEY
    try:
        _supabase_client = create_client(settings.SUPABASE_URL, key)
        logger.info("Supabase client initialised  url=%s", settings.SUPABASE_URL)
        return _supabase_client
    except Exception:
        logger.exception("Failed to create Supabase client")
        raise


# ── asyncpg pool ─────────────────────────────────────────────────────────


async def get_asyncpg_pool(
    *,
    min_size: int = 2,
    max_size: int = 10,
) -> asyncpg.Pool:
    """
    Return a shared asyncpg connection pool.

    The pool is created lazily on first call.  Requires
    ``SUPABASE_DB_URL`` to be set in the environment.

    Args:
        min_size: Minimum number of connections kept open.
        max_size: Maximum number of connections in the pool.

    Returns:
        An initialised :class:`asyncpg.Pool`.

    Raises:
        ValueError: If ``SUPABASE_DB_URL`` is empty.
        asyncpg.PostgresError: On connection failure.
    """
    global _asyncpg_pool
    if _asyncpg_pool is not None:
        return _asyncpg_pool

    settings = get_settings()
    if not settings.SUPABASE_DB_URL:
        raise ValueError(
            "SUPABASE_DB_URL is not configured. "
            "Set it in your .env to use direct database connections."
        )

    try:
        _asyncpg_pool = await asyncpg.create_pool(
            dsn=settings.SUPABASE_DB_URL,
            min_size=min_size,
            max_size=max_size,
            command_timeout=30,
        )
        logger.info(
            "asyncpg pool created  min=%d  max=%d",
            min_size,
            max_size,
        )
        return _asyncpg_pool
    except Exception:
        logger.exception("Failed to create asyncpg pool")
        raise


async def close_asyncpg_pool() -> None:
    """Gracefully close the asyncpg pool if it exists."""
    global _asyncpg_pool
    if _asyncpg_pool is not None:
        await _asyncpg_pool.close()
        _asyncpg_pool = None
        logger.info("asyncpg pool closed")


# ── psycopg2 (sync) ─────────────────────────────────────────────────────


def get_psycopg2_connection(
    db_url: Optional[str] = None,
    *,
    autocommit: bool = False,
) -> psycopg2.extensions.connection:
    """
    Open a synchronous psycopg2 connection.

    Intended for one-off operations like migrations or schema checks.
    The caller is responsible for closing the connection.

    Args:
        db_url: Explicit DSN.  Falls back to ``SUPABASE_DB_URL``.
        autocommit: Whether to enable autocommit on the connection.

    Returns:
        A live psycopg2 connection.

    Raises:
        ValueError: If no database URL is available.
        psycopg2.OperationalError: On connection failure.
    """
    dsn = db_url or get_settings().SUPABASE_DB_URL
    if not dsn:
        raise ValueError(
            "No database URL provided and SUPABASE_DB_URL is not configured."
        )

    try:
        conn = psycopg2.connect(dsn)
        conn.autocommit = autocommit
        logger.debug("psycopg2 connection opened  autocommit=%s", autocommit)
        return conn
    except psycopg2.OperationalError:
        logger.exception("Failed to connect via psycopg2")
        raise
