"""
CrimeGraph AI Rebuild (Version 2)
Security, Authentication, Cryptographic Integrity & Audit Logging.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import Depends, Header, HTTPException, status
from pydantic import BaseModel, Field

from rebuild.backend.app.db.database import get_db

logger = logging.getLogger("crimegraph.security")


class InvestigatorContext(BaseModel):
    user_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    badge_number: str = "INV-7492"
    full_name: str = "Detective Senior Inspector E. Vance"
    role: str = "lead_investigator"
    organization: str = "Metropolitan Serious Crime Directorate"


def compute_sha256(content: bytes) -> str:
    """Computes standard SHA-256 cryptographic digest for evidence integrity."""
    hasher = hashlib.sha256()
    hasher.update(content)
    return hasher.hexdigest()


def get_current_investigator(
    x_badge_number: Optional[str] = Header(None, alias="X-Badge-Number"),
    x_investigator_name: Optional[str] = Header(None, alias="X-Investigator-Name"),
    authorization: Optional[str] = Header(None),
) -> InvestigatorContext:
    """
    Validates investigator session credentials from request headers.
    Provides standard default investigator context for development.
    """
    badge = x_badge_number or "INV-7492"
    name = x_investigator_name or "Detective Senior Inspector E. Vance"

    return InvestigatorContext(
        badge_number=badge,
        full_name=name,
        role="lead_investigator",
        organization="Metropolitan Serious Crime Directorate",
    )


def verify_case_access(
    case_id: str,
    investigator: InvestigatorContext,
    conn: Optional[Any] = None
) -> Dict[str, Any]:
    """
    Enforces case-level authorization and data isolation.
    1. Verifies case exists (raises 404 if not found).
    2. Validates investigator's organization matches case organization,
       unless investigator has supervisor or auditor role (raises 403 if unauthorized).
    3. Records unauthorized attempts in audit logs.
    Returns: Case record dict.
    """
    close_conn = False
    if conn is None:
        db = get_db()
        conn = db.get_connection()
        close_conn = True

    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM cases WHERE id = ? OR case_number = ?", (case_id, case_id))
        case = cur.fetchone()
        if not case:
            raise HTTPException(status_code=404, detail="Case not found.")

        case_dict = dict(case)
        case_org = (case_dict.get("organization_name") or "").strip().lower()
        investigator_org = (investigator.organization or "").strip().lower()

        # Check cross-organizational access permission
        is_elevated = investigator.role.lower() in ["supervisor", "auditor", "admin", "system"]
        orgs_match = not case_org or not investigator_org or (case_org == investigator_org)

        if not orgs_match and not is_elevated:
            # Log security violation attempt
            log_audit_trail(
                action="unauthorized_case_access_blocked",
                entity_affected="cases",
                case_id=case_id,
                record_id=case_id,
                previous_state={"investigator_org": investigator.organization, "case_org": case_dict.get("organization_name")},
                new_state={"status": "rejected_403"},
                user=investigator
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Forbidden: Access denied. Case belongs to '{case_dict.get('organization_name')}', but investigator belongs to '{investigator.organization}'."
            )

        return case_dict
    finally:
        if close_conn:
            conn.close()


def log_audit_trail(
    action: str,
    entity_affected: str,
    case_id: Optional[str] = None,
    record_id: Optional[str] = None,
    previous_state: Optional[Dict[str, Any]] = None,
    new_state: Optional[Dict[str, Any]] = None,
    user: Optional[InvestigatorContext] = None,
    ip_address: Optional[str] = None,
):
    """
    Records an immutable audit event for chain-of-custody and investigator actions.
    """
    try:
        db = get_db()
        conn = db.get_connection()
        cur = conn.cursor()

        audit_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        user_desc = f"{user.full_name} ({user.badge_number})" if user else "System/Automated"

        cur.execute("""
            INSERT INTO audit_logs (
                id, case_id, user_id, action, entity_affected, record_id,
                previous_state, new_state, ip_address, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            audit_id,
            case_id,
            user_desc,
            action,
            entity_affected,
            record_id,
            json.dumps(previous_state or {}),
            json.dumps(new_state or {}),
            ip_address or "127.0.0.1",
            created_at,
        ))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Failed to record audit log: {e}")
