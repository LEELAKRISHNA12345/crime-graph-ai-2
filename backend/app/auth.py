"""
Authentication module for CrimeGraph AI.

Provides FastAPI dependency get_current_user to validate Supabase JWT tokens.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Optional, Tuple

_app_dir = Path(__file__).resolve().parent
_root_dir = _app_dir.parent.parent
for _p in [str(_app_dir), str(_root_dir)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fastapi import Header, HTTPException, status

try:
    from db import supabase
except ImportError:
    from backend.app.db import supabase

logger = logging.getLogger(__name__)


def extract_bearer_token(authorization: Optional[str]) -> str:
    """Extract and validate format of Bearer token from Authorization header."""
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )

    parts = authorization.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header format. Expected 'Bearer <token>'",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = parts[1].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is empty",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token


def get_current_user(authorization: Optional[str] = Header(None)) -> str:
    """
    FastAPI dependency that reads the 'Authorization: Bearer <token>' header,
    validates the token with Supabase Auth, and returns the user id (uuid as str).

    Raises HTTP 401 if the token is missing or invalid.
    """
    token = extract_bearer_token(authorization)
    try:
        response = supabase.auth.get_user(token)
        if not response or not response.user or not response.user.id:
            logger.warning("Supabase get_user returned empty user object")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return str(response.user.id)
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Token validation failed with Supabase: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {str(exc)}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user_and_token(
    authorization: Optional[str] = Header(None),
) -> Tuple[str, str]:
    """
    FastAPI dependency returning both the validated user id and the raw token
    for making RLS-scoped calls to Supabase PostgREST.
    """
    token = extract_bearer_token(authorization)
    try:
        response = supabase.auth.get_user(token)
        if not response or not response.user or not response.user.id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return str(response.user.id), token
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {str(exc)}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
