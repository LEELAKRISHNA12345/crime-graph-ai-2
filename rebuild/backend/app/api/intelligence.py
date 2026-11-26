"""
CrimeGraph AI Rebuild (Version 2)
Feature 5 — Cross-Evidence Intelligence API Endpoints.
Allows investigators to correlate multi-format evidence within a case,
audit candidate entity matches, detect timeline discrepancies, and examine contradictions.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from rebuild.backend.app.core.security import (
    InvestigatorContext,
    get_current_investigator,
    log_audit_trail,
    verify_case_access,
)
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.db.neo4j_client import get_neo4j_client
from rebuild.backend.app.services.cross_evidence_engine import CrossEvidenceEngine

logger = logging.getLogger("crimegraph.intelligence_api")
router = APIRouter(prefix="/intelligence", tags=["Cross-Evidence Intelligence"])


class CorrelationReviewPayload(BaseModel):
    review_status: str = Field(..., example="verified")  # candidate, investigator_reviewed, verified, rejected
    reviewer_notes: Optional[str] = Field(None, example="Corroborated by secondary gate witness testimony.")


@router.post("/case/{case_id}/correlate")
def trigger_cross_evidence_correlation(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Triggers the Cross-Evidence Intelligence engine to correlate multi-format findings across exhibits.
    Enforces case-level authorization and logs audit trail.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        result = CrossEvidenceEngine.correlate_case(case_id=case_id, conn=conn)

        log_audit_trail(
            action="cross_evidence_correlated",
            entity_affected="evidence_correlations",
            case_id=case_id,
            new_state=result,
            user=investigator
        )
        return result
    finally:
        conn.close()


@router.get("/case/{case_id}/correlations")
def list_case_correlations(
    case_id: str,
    correlation_type: Optional[str] = Query(None, description="entity_match, relationship, timeline_discrepancy, contradiction"),
    review_status: Optional[str] = Query(None, description="candidate, investigator_reviewed, verified, rejected"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Retrieves stored cross-evidence correlations with consistent pagination.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        where_clauses = ["case_id = ?"]
        params: List[Any] = [case_id]

        safe_type = correlation_type if isinstance(correlation_type, str) else None
        safe_status = review_status if isinstance(review_status, str) else None
        safe_limit = limit if isinstance(limit, int) else 50
        safe_offset = offset if isinstance(offset, int) else 0

        if safe_type:
            where_clauses.append("correlation_type = ?")
            params.append(safe_type)
        if safe_status:
            where_clauses.append("review_status = ?")
            params.append(safe_status)

        where_sql = " AND ".join(where_clauses)

        # 1. Exact count query
        cur.execute(f"SELECT COUNT(*) as total FROM evidence_correlations WHERE {where_sql}", tuple(params))
        total_count = cur.fetchone()["total"]

        # 2. Data query using EXACT same where clauses
        data_params = list(params) + [safe_limit, safe_offset]
        cur.execute(
            f"SELECT * FROM evidence_correlations WHERE {where_sql} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            tuple(data_params)
        )
        rows = [dict(r) for r in cur.fetchall()]

        for r in rows:
            try:
                r["supporting_source_refs"] = json.loads(r.get("supporting_source_refs") or "[]")
            except Exception:
                pass
            try:
                r["contradicting_source_refs"] = json.loads(r.get("contradicting_source_refs") or "[]")
            except Exception:
                pass

        return {
            "case_id": case_id,
            "total": total_count,
            "limit": limit,
            "offset": offset,
            "correlations": rows
        }
    finally:
        conn.close()


@router.get("/case/{case_id}/candidate-matches")
def get_candidate_entity_matches(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Returns candidate entity matches suggested across different exhibits.
    Never automatically merges records into a single confirmed identity.
    """
    return list_case_correlations(
        case_id=case_id,
        correlation_type="entity_match",
        limit=100,
        offset=0,
        investigator=investigator
    )


@router.get("/case/{case_id}/timeline-inconsistencies")
def get_timeline_inconsistencies(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Returns detected temporal discrepancies and conflicting timestamps across exhibits.
    """
    return list_case_correlations(
        case_id=case_id,
        correlation_type="timeline_discrepancy",
        limit=100,
        offset=0,
        investigator=investigator
    )


@router.get("/case/{case_id}/contradictions")
def get_case_contradictions(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Returns detected contradictions and factual inconsistencies across exhibits with recommendations.
    """
    return list_case_correlations(
        case_id=case_id,
        correlation_type="contradiction",
        limit=100,
        offset=0,
        investigator=investigator
    )


@router.get("/case/{case_id}/graph")
def get_intelligence_graph(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Returns visual intelligence graph nodes and links for the case,
    annotated with review statuses (candidate, investigator_reviewed, verified, contradicted).
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        # Fetch entities
        cur.execute("SELECT * FROM entities WHERE case_id = ?", (case_id,))
        entity_rows = [dict(r) for r in cur.fetchall()]

        # Fetch relationships
        cur.execute("SELECT * FROM relationships WHERE case_id = ?", (case_id,))
        rel_rows = [dict(r) for r in cur.fetchall()]

        # Fetch correlations
        cur.execute("SELECT * FROM evidence_correlations WHERE case_id = ?", (case_id,))
        corr_rows = [dict(r) for r in cur.fetchall()]

        nodes = []
        for e in entity_rows:
            nodes.append({
                "id": e["id"],
                "name": e["name"],
                "type": e["entity_type"],
                "category": e.get("sub_category", "entity"),
                "status": e.get("provisional_status", "provisional"),
                "confidence": e.get("confidence_score", 0.8),
                "primary_evidence_id": e.get("primary_evidence_id")
            })

        links = []
        for r in rel_rows:
            links.append({
                "id": r["id"],
                "source": r["source_entity_id"],
                "target": r["target_entity_id"],
                "type": r["relationship_type"],
                "status": r.get("verification_status", "provisional"),
                "confidence": r.get("confidence_score", 0.75),
                "citation": r.get("citation_details", "")
            })

        return {
            "case_id": case_id,
            "node_count": len(nodes),
            "edge_count": len(links),
            "correlations_count": len(corr_rows),
            "nodes": nodes,
            "links": links
        }
    finally:
        conn.close()


@router.post("/correlations/{correlation_id}/review")
def review_correlation(
    correlation_id: str,
    payload: CorrelationReviewPayload,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Allows human investigator to review, verify, or reject a candidate correlation.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM evidence_correlations WHERE id = ?", (correlation_id,))
        corr = cur.fetchone()
        if not corr:
            raise HTTPException(status_code=404, detail="Correlation not found.")

        corr_dict = dict(corr)
        case_id = corr_dict["case_id"]
        verify_case_access(case_id, investigator, conn)

        allowed_statuses = ["candidate", "investigator_reviewed", "verified", "rejected"]
        if payload.review_status not in allowed_statuses:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid review_status. Must be one of: {', '.join(allowed_statuses)}"
            )

        cur.execute(
            "UPDATE evidence_correlations SET review_status = ? WHERE id = ?",
            (payload.review_status, correlation_id)
        )
        conn.commit()

        log_audit_trail(
            action="correlation_reviewed",
            entity_affected="evidence_correlations",
            case_id=case_id,
            record_id=correlation_id,
            previous_state={"review_status": corr_dict.get("review_status")},
            new_state={"review_status": payload.review_status, "notes": payload.reviewer_notes},
            user=investigator
        )

        return {
            "correlation_id": correlation_id,
            "case_id": case_id,
            "status": "updated",
            "previous_review_status": corr_dict.get("review_status"),
            "new_review_status": payload.review_status,
            "reviewer": investigator.full_name,
            "badge_number": investigator.badge_number,
            "notes": payload.reviewer_notes
        }
    finally:
        conn.close()
