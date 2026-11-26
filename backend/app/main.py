"""
Main FastAPI Application for CrimeGraph AI (Pair 1 Supabase Integration).
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure backend/app and project root are in sys.path
_app_dir = Path(__file__).resolve().parent
_root_dir = _app_dir.parent.parent
for _p in [str(_app_dir), str(_root_dir)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from auth import get_current_user, get_current_user_and_token
    from db import get_db, supabase
except ImportError:
    from backend.app.auth import get_current_user, get_current_user_and_token
    from backend.app.db import get_db, supabase

logger = logging.getLogger("crimegraph_api")

app = FastAPI(
    title="CrimeGraph AI — Supabase Intelligence API",
    version="1.0.0",
    description="Supabase-integrated backend for CrimeGraph AI with RLS enforcement.",
)

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CaseCreateRequest(BaseModel):
    case_code: str = Field(..., description="Unique case code identifier", example="CASE-2026-001")
    title: str = Field(..., description="Title of the investigation case", example="Downtown Jewelry District Breach")
    location: Optional[str] = Field(None, description="Physical location of the incident", example="New York, NY")
    incident_date: Optional[str] = Field(None, description="Date of the incident in YYYY-MM-DD format", example="2026-11-01")


@app.get("/health", tags=["System"])
@app.get("/api/health", tags=["System"])
def health_check():
    """Unauthenticated health check endpoint."""
    return {"status": "healthy"}


@app.get("/api/cases", tags=["Cases"], response_model=List[Dict[str, Any]])
def get_cases(
    user_and_token: tuple[str, str] = Depends(get_current_user_and_token),
):
    """
    Get all cases the current authenticated user is a member of.
    Row Level Security (RLS) is enforced via Supabase PostgREST token.
    """
    user_id, token = user_and_token
    db = get_db(token)
    try:
        response = db.table("cases").select("*").execute()
        return response.data or []
    except Exception as exc:
        logger.error("Failed to fetch cases for user %s: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while querying cases: {str(exc)}",
        ) from exc


@app.post(
    "/api/cases",
    tags=["Cases"],
    status_code=status.HTTP_201_CREATED,
    response_model=Dict[str, Any],
)
def create_case(
    payload: CaseCreateRequest,
    user_and_token: tuple[str, str] = Depends(get_current_user_and_token),
):
    """
    Create a new case, add creator to case_members, and log action in audit_logs.
    All operations are performed with the user's Supabase token to satisfy RLS checks.
    """
    user_id, token = user_and_token
    db = get_db(token)

    # 1. Insert into cases table
    case_row = {
        "case_code": payload.case_code,
        "title": payload.title,
        "created_by": user_id,
    }
    if payload.location is not None:
        case_row["location"] = payload.location
    if payload.incident_date is not None:
        case_row["incident_date"] = payload.incident_date

    try:
        case_resp = db.table("cases").insert(case_row).execute()
    except Exception as exc:
        logger.error("Error inserting case: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to create case: {str(exc)}",
        ) from exc

    if not case_resp.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Case creation returned no data from database",
        )

    created_case = case_resp.data[0]
    case_id = created_case["id"]

    # 2. Add creator to case_members table
    try:
        member_row = {
            "case_id": case_id,
            "user_id": user_id,
            "role": "investigator",
        }
        db.table("case_members").insert(member_row).execute()
    except Exception as exc:
        logger.error("Error adding creator %s to case_members for %s: %s", user_id, case_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to add case membership: {str(exc)}",
        ) from exc

    # 3. Write row to audit_logs table
    try:
        audit_row = {
            "case_id": case_id,
            "user_id": user_id,
            "action": "case_created",
            "details": {
                "case_code": payload.case_code,
                "title": payload.title,
                "location": payload.location,
                "incident_date": payload.incident_date,
            },
        }
        db.table("audit_logs").insert(audit_row).execute()
    except Exception as exc:
        logger.error("Error recording audit log for case %s: %s", case_id, exc)
        # We log and can still return the created case or raise error as per security requirements
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to write audit log: {str(exc)}",
        ) from exc

    return created_case
