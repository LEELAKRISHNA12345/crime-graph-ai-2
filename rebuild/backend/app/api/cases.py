"""
CrimeGraph AI Rebuild (Version 2)
Module 1 — Case Manager API.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from rebuild.backend.app.core.security import InvestigatorContext, get_current_investigator, log_audit_trail
from rebuild.backend.app.db.database import get_db

logger = logging.getLogger("crimegraph.cases")
router = APIRouter(prefix="/cases", tags=["Case Manager"])


class CaseCreatePayload(BaseModel):
    case_number: str = Field(..., example="CASE-2026-0881")
    title: str = Field(..., example="The Obsidian Harbor Breach")
    description: str = Field(..., example="Unauthorized perimeter intrusion and cryptographic vault breach at Port Terminal 4.")
    incident_type: Optional[str] = Field("Perimeter Breach & Data Theft", example="Perimeter Breach & Data Theft")
    incident_date: Optional[str] = Field(None, example="2026-11-12T22:15:00Z")
    priority: Optional[str] = Field("high", example="high")
    organization_name: Optional[str] = Field(None, example="Metropolitan Serious Crime Directorate")


class CaseUpdateStatusPayload(BaseModel):
    status: str = Field(..., example="completed") # active, completed, closed, reopened
    reason: Optional[str] = Field(None, example="All primary suspects identified and evidentiary chain established.")


@router.post("", status_code=status.HTTP_201_CREATED)
def create_case(
    payload: CaseCreatePayload,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Creates a new investigation case."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    # Check case number uniqueness
    cur.execute("SELECT id FROM cases WHERE case_number = ?", (payload.case_number,))
    if cur.fetchone():
        conn.close()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Case with number '{payload.case_number}' already exists."
        )

    case_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    cur.execute("""
        INSERT INTO cases (
            id, case_number, title, description, incident_type,
            incident_date, status, lead_investigator_name, organization_name,
            priority, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, ?)
    """, (
        case_id,
        payload.case_number,
        payload.title,
        payload.description,
        payload.incident_type,
        payload.incident_date or now,
        investigator.full_name,
        payload.organization_name or investigator.organization,
        payload.priority or "medium",
        now,
        now,
    ))
    conn.commit()
    conn.close()

    log_audit_trail(
        action="case_created",
        entity_affected="cases",
        case_id=case_id,
        record_id=case_id,
        new_state=payload.model_dump(),
        user=investigator,
    )

    return {
        "id": case_id,
        "case_number": payload.case_number,
        "title": payload.title,
        "status": "active",
        "lead_investigator_name": investigator.full_name,
        "created_at": now,
        "message": "Investigation case created successfully."
    }


@router.get("")
def list_cases(
    status_filter: Optional[str] = Query(None, alias="status"),
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Retrieves all cases, optionally filtered by status (active, completed, closed, reopened)."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    order_clause = "ORDER BY CASE WHEN case_number LIKE 'CASE-DEMO%' THEN 0 ELSE 1 END, created_at DESC"
    if status_filter:
        cur.execute(f"SELECT * FROM cases WHERE status = ? {order_clause}", (status_filter,))
    else:
        cur.execute(f"SELECT * FROM cases {order_clause}")

    rows = cur.fetchall()
    conn.close()

    cases = [dict(row) for row in rows]
    return {"cases": cases, "total": len(cases)}


@router.get("/{case_id}")
def get_case(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Retrieves detailed case information including evidence count and investigation status."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case_row = cur.fetchone()
    if not case_row:
        conn.close()
        raise HTTPException(status_code=404, detail="Case not found.")

    case_data = dict(case_row)

    # Count associated evidence and entities
    cur.execute("SELECT count(*) as count FROM evidence WHERE case_id = ?", (case_id,))
    case_data["evidence_count"] = cur.fetchone()["count"]

    cur.execute("SELECT count(*) as count FROM entities WHERE case_id = ?", (case_id,))
    case_data["entities_count"] = cur.fetchone()["count"]

    conn.close()
    return case_data


@router.patch("/{case_id}/status")
def update_case_status(
    case_id: str,
    payload: CaseUpdateStatusPayload,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Updates case status (active, completed, closed, reopened) with reason and timestamp."""
    valid_statuses = ["active", "completed", "closed", "reopened"]
    if payload.status not in valid_statuses:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status '{payload.status}'. Must be one of {valid_statuses}."
        )

    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case_row = cur.fetchone()
    if not case_row:
        conn.close()
        raise HTTPException(status_code=404, detail="Case not found.")

    previous_case = dict(case_row)
    now = datetime.now(timezone.utc).isoformat()

    closed_at = now if payload.status == "closed" else previous_case.get("closed_at")
    closed_reason = payload.reason if payload.status == "closed" else previous_case.get("closed_reason")
    reopened_at = now if payload.status == "reopened" else previous_case.get("reopened_at")
    reopened_reason = payload.reason if payload.status == "reopened" else previous_case.get("reopened_reason")

    cur.execute("""
        UPDATE cases SET
            status = ?,
            closed_at = ?,
            closed_reason = ?,
            reopened_at = ?,
            reopened_reason = ?,
            updated_at = ?
        WHERE id = ?
    """, (payload.status, closed_at, closed_reason, reopened_at, reopened_reason, now, case_id))

    conn.commit()
    conn.close()

    log_audit_trail(
        action=f"case_status_changed_to_{payload.status}",
        entity_affected="cases",
        case_id=case_id,
        record_id=case_id,
        previous_state={"status": previous_case["status"]},
        new_state={"status": payload.status, "reason": payload.reason},
        user=investigator,
    )

    return {
        "case_id": case_id,
        "previous_status": previous_case["status"],
        "new_status": payload.status,
        "updated_at": now,
        "message": f"Case status successfully updated to '{payload.status}'."
    }
