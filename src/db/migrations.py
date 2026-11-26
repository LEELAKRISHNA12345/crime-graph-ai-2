"""
Database migration utilities.

Provides functions to create, drop, and verify the CrimeGraph AI
database schema using synchronous psycopg2 connections.
"""

from __future__ import annotations

import logging
from typing import Optional

import psycopg2

from src.db.schema import CREATE_ALL_TABLES_SQL, DROP_ALL_TABLES_SQL

logger = logging.getLogger(__name__)

# Tables we expect to exist when the schema is fully applied.
_EXPECTED_TABLES: frozenset[str] = frozenset(
    {
        "cases",
        "case_versions",
        "persons",
        "case_persons",
        "locations",
        "case_locations",
        "evidence",
        "evidence_versions",
        "forensic_reports",
        "events",
        "statements",
        "graph_nodes",
        "graph_edges",
        "investigation_findings",
        "ai_analyses",
        "source_references",
        "embeddings",
    }
)


def run_migrations(db_url: str, *, schema: str = "public") -> None:
    """
    Apply the full CrimeGraph schema to the target database.

    Executes all DDL inside a single transaction.  If any statement fails
    the entire migration is rolled back.

    Args:
        db_url: PostgreSQL connection string.
        schema: Target schema (default ``public``).

    Raises:
        psycopg2.Error: On any database error (transaction is rolled back).
    """
    conn: Optional[psycopg2.extensions.connection] = None
    try:
        conn = psycopg2.connect(db_url)
        conn.autocommit = False
        with conn.cursor() as cur:
            # Ensure we're operating in the correct schema
            cur.execute(f"SET search_path TO {schema};")
            logger.info("Running schema migrations …")
            cur.execute(CREATE_ALL_TABLES_SQL)
        conn.commit()
        logger.info("Schema migrations applied successfully.")
    except psycopg2.Error:
        if conn is not None:
            conn.rollback()
        logger.exception("Migration failed – transaction rolled back.")
        raise
    finally:
        if conn is not None:
            conn.close()


def drop_all(db_url: str, *, schema: str = "public") -> None:
    """
    Drop every CrimeGraph table, type, and function.

    .. warning::
        This is destructive and irreversible.  Use only in development
        or test environments.

    Args:
        db_url: PostgreSQL connection string.
        schema: Target schema (default ``public``).
    """
    conn: Optional[psycopg2.extensions.connection] = None
    try:
        conn = psycopg2.connect(db_url)
        conn.autocommit = False
        with conn.cursor() as cur:
            cur.execute(f"SET search_path TO {schema};")
            logger.warning("Dropping ALL CrimeGraph tables …")
            cur.execute(DROP_ALL_TABLES_SQL)
        conn.commit()
        logger.info("All tables dropped.")
    except psycopg2.Error:
        if conn is not None:
            conn.rollback()
        logger.exception("Drop failed – transaction rolled back.")
        raise
    finally:
        if conn is not None:
            conn.close()


def check_schema(db_url: str, *, schema: str = "public") -> bool:
    """
    Verify that every expected table exists in the database.

    Args:
        db_url: PostgreSQL connection string.
        schema: Target schema (default ``public``).

    Returns:
        ``True`` if all expected tables are present, ``False`` otherwise.
    """
    conn: Optional[psycopg2.extensions.connection] = None
    try:
        conn = psycopg2.connect(db_url)
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = %s
                  AND table_type = 'BASE TABLE';
                """,
                (schema,),
            )
            existing_tables = {row[0] for row in cur.fetchall()}

        missing = _EXPECTED_TABLES - existing_tables
        if missing:
            logger.warning("Missing tables: %s", ", ".join(sorted(missing)))
            return False

        logger.info("Schema check passed – all %d tables present.", len(_EXPECTED_TABLES))
        return True
    except psycopg2.Error:
        logger.exception("Schema check failed due to connection error.")
        return False
    finally:
        if conn is not None:
            conn.close()
