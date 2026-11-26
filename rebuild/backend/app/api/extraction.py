"""
CrimeGraph AI Rebuild (Version 2)
Feature 4: AI Information Extraction API.

Provides endpoints to trigger AI information extraction, query extracted entities,
events, statements, source traceability, and extraction job status.
Includes case-level authorization, safe connection cleanup, and accurate pagination.
"""

from __future__ import annotations

import json
import logging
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
from rebuild.backend.app.services.ai_extractor import get_ai_extractor

logger = logging.getLogger("crimegraph.extraction_api")
router = APIRouter(prefix="/extraction", tags=["AI Information Extraction"])


@router.post("/case/{case_id}/extract", status_code=status.HTTP_200_OK)
def trigger_case_extractions(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Triggers AI information extraction across all evidence items in a case.
    Extracts provisional entities, unmerged name mentions, temporal events,
    and attributed statements. Enforces case-level authorization.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()
        cur.execute("SELECT id, file_name FROM evidence WHERE case_id = ?", (case_id,))
        evidence_items = cur.fetchall()

        extractor = get_ai_extractor()
        summary = []
        total_records = 0

        for evi in evidence_items:
            res = extractor.extract_and_store_for_evidence(
                case_id=case_id,
                evidence_id=evi["id"],
                db_conn=conn
            )
            total_records += res.get("total_extracted_records", 0)
            summary.append({
                "evidence_id": evi["id"],
                "file_name": evi["file_name"],
                "records_extracted": res.get("total_extracted_records", 0),
                "status": res.get("status", "completed")
            })

        log_audit_trail(
            action="ai_information_extraction_triggered",
            entity_affected="ai_extractions",
            case_id=case_id,
            new_state={"evidence_count": len(evidence_items), "total_records": total_records},
            user=investigator
        )

        return {
            "case_id": case_id,
            "evidence_processed_count": len(evidence_items),
            "total_extracted_records": total_records,
            "evidence_summary": summary,
            "message": "AI Information Extraction executed successfully across all case evidence."
        }
    finally:
        conn.close()


@router.post("/evidence/{evidence_id}/extract", status_code=status.HTTP_200_OK)
def trigger_evidence_extraction(
    evidence_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Triggers AI information extraction for a specific evidence exhibit.
    Enforces case-level authorization.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, case_id, file_name FROM evidence WHERE id = ?", (evidence_id,))
        evi = cur.fetchone()
        if not evi:
            raise HTTPException(status_code=404, detail="Evidence not found.")

        verify_case_access(evi["case_id"], investigator, conn)

        extractor = get_ai_extractor()
        res = extractor.extract_and_store_for_evidence(
            case_id=evi["case_id"],
            evidence_id=evidence_id,
            db_conn=conn
        )
        return res
    finally:
        conn.close()


@router.get("/case/{case_id}/entities")
def get_extracted_entities(
    case_id: str,
    entity_type: Optional[str] = Query(None, description="person, location, organization, vehicle, contact_detail"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Retrieves extracted entity mentions with source references and uncertainty information.
    Guarantees: Mentions are provisional and unmerged.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        safe_entity_type = entity_type if isinstance(entity_type, str) else None
        safe_limit = limit if isinstance(limit, int) else 100
        safe_offset = offset if isinstance(offset, int) else 0

        # Query conditions
        where_clause = "WHERE a.case_id = ? AND a.entity_or_event_type LIKE 'entity_%'"
        params: List[Any] = [case_id]
        if safe_entity_type:
            where_clause += " AND a.entity_or_event_type = ?"
            params.append(f"entity_{safe_entity_type}")

        # Total count query using exact same WHERE conditions
        count_sql = f"SELECT count(*) as count FROM ai_extractions a {where_clause}"
        cur.execute(count_sql, tuple(params))
        total = cur.fetchone()["count"]

        # Data query with pagination
        data_sql = f"""
            SELECT a.*, e.file_name, e.evidence_number
            FROM ai_extractions a
            JOIN evidence e ON a.evidence_id = e.id
            {where_clause}
            ORDER BY a.created_at DESC LIMIT ? OFFSET ?
        """
        data_params = list(params) + [safe_limit, safe_offset]
        cur.execute(data_sql, tuple(data_params))
        rows = cur.fetchall()

        results = []
        for r in rows:
            d = dict(r)
            if d.get("uncertainty_information"):
                try:
                    d["uncertainty_information"] = json.loads(d["uncertainty_information"])
                except Exception:
                    pass
            results.append(d)

        return {
            "case_id": case_id,
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "entities": results
        }
    finally:
        conn.close()


@router.get("/case/{case_id}/events")
def get_extracted_events(
    case_id: str,
    temporal_precision: Optional[str] = Query(None, description="explicit, estimated, unknown"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Retrieves extracted temporal events with participants, source references,
    and explicit vs. estimated status. Accurately paginates with matching count.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        safe_precision = temporal_precision if isinstance(temporal_precision, str) else None
        safe_limit = limit if isinstance(limit, int) else 100
        safe_offset = offset if isinstance(offset, int) else 0

        where_clause = "WHERE a.case_id = ? AND a.entity_or_event_type = 'event'"
        params: List[Any] = [case_id]
        if safe_precision:
            where_clause += " AND a.uncertainty_information LIKE ?"
            params.append(f'%"{safe_precision}"%')

        count_sql = f"SELECT count(*) as count FROM ai_extractions a {where_clause}"
        cur.execute(count_sql, tuple(params))
        total = cur.fetchone()["count"]

        data_sql = f"""
            SELECT a.*, e.file_name, e.evidence_number
            FROM ai_extractions a
            JOIN evidence e ON a.evidence_id = e.id
            {where_clause}
            ORDER BY a.created_at DESC LIMIT ? OFFSET ?
        """
        data_params = list(params) + [safe_limit, safe_offset]
        cur.execute(data_sql, tuple(data_params))
        rows = cur.fetchall()

        events = []
        for r in rows:
            d = dict(r)
            if d.get("uncertainty_information"):
                try:
                    d["uncertainty_information"] = json.loads(d["uncertainty_information"])
                except Exception:
                    pass
            if d.get("participants"):
                try:
                    d["participants"] = json.loads(d["participants"])
                except Exception:
                    pass
            events.append(d)

        return {
            "case_id": case_id,
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "events": events
        }
    finally:
        conn.close()


@router.get("/case/{case_id}/statements")
def get_extracted_statements(
    case_id: str,
    speaker: Optional[str] = Query(None),
    is_allegation: Optional[bool] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    CRITICAL CORRECTION (Quality Audit Point 2):
    Retrieves extracted statements and claims with speaker attribution and allegation status.
    Guarantees:
    - Result query and count query use the EXACT same WHERE conditions.
    - Excludes LIMIT and OFFSET from count query.
    - Accurately handles nullable allegation status without silently treating unknown as false.
    - Enforces case authorization.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        safe_speaker = speaker if isinstance(speaker, str) else None
        safe_is_allegation = is_allegation if isinstance(is_allegation, bool) else None
        safe_limit = limit if isinstance(limit, int) else 100
        safe_offset = offset if isinstance(offset, int) else 0

        # Build parameterized WHERE clause
        where_conditions = ["a.case_id = ?", "a.entity_or_event_type = 'statement_claim'"]
        params: List[Any] = [case_id]

        if safe_speaker:
            where_conditions.append("a.speaker_attribution LIKE ?")
            params.append(f"%{safe_speaker}%")

        if safe_is_allegation is not None:
            if safe_is_allegation is True:
                where_conditions.append("a.is_allegation = 1")
            else:
                where_conditions.append("a.is_allegation = 0")

        where_clause = " WHERE " + " AND ".join(where_conditions)

        # 1. Total Count Query (Uses EXACT same WHERE conditions, excludes LIMIT/OFFSET)
        count_sql = f"SELECT count(*) as count FROM ai_extractions a {where_clause}"
        cur.execute(count_sql, tuple(params))
        total = cur.fetchone()["count"]

        # 2. Data Query with Pagination
        data_sql = f"""
            SELECT a.*, e.file_name, e.evidence_number
            FROM ai_extractions a
            JOIN evidence e ON a.evidence_id = e.id
            {where_clause}
            ORDER BY a.created_at DESC LIMIT ? OFFSET ?
        """
        data_params = list(params) + [safe_limit, safe_offset]
        cur.execute(data_sql, tuple(data_params))
        rows = cur.fetchall()

        statements = []
        for r in rows:
            d = dict(r)
            d["is_allegation"] = bool(d["is_allegation"]) if d["is_allegation"] is not None else None
            if d.get("uncertainty_information"):
                try:
                    d["uncertainty_information"] = json.loads(d["uncertainty_information"])
                except Exception:
                    pass
            statements.append(d)

        return {
            "case_id": case_id,
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "statements": statements
        }
    finally:
        conn.close()


@router.get("/{extraction_id}/source")
def get_extraction_source(
    extraction_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Returns complete source traceability for an extracted item:
    Evidence exhibit, file reference, hash, exact citation, extraction method,
    model name, version, and uncertainty info.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        sql = """
            SELECT a.*, e.evidence_number, e.file_name, e.file_path, e.file_hash_sha256,
                   e.source_type, e.chain_of_custody_officer, e.collection_date
            FROM ai_extractions a
            JOIN evidence e ON a.evidence_id = e.id
            WHERE a.id = ?
        """
        cur.execute(sql, (extraction_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Extraction record not found.")

        # Check authorization on parent case
        verify_case_access(row["case_id"], investigator, conn)

        res = dict(row)
        if res.get("uncertainty_information"):
            try:
                res["uncertainty_information"] = json.loads(res["uncertainty_information"])
            except Exception:
                pass
        if res.get("participants"):
            try:
                res["participants"] = json.loads(res["participants"])
            except Exception:
                pass
        res["is_allegation"] = bool(res.get("is_allegation")) if res.get("is_allegation") is not None else None
        res["is_traceable"] = bool(res.get("source_location_ref") and res.get("source_location_type") != "untraceable")

        return res
    finally:
        conn.close()


@router.get("/case/{case_id}/status")
def get_case_extraction_status(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Retrieves the status, total counts, and model diagnostics for AI Information Extraction in a case.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        cur.execute("SELECT count(*) as count FROM ai_extractions WHERE case_id = ?", (case_id,))
        total_extractions = cur.fetchone()["count"]

        cur.execute("SELECT entity_or_event_type, count(*) as count FROM ai_extractions WHERE case_id = ? GROUP BY entity_or_event_type", (case_id,))
        breakdown = {r["entity_or_event_type"]: r["count"] for r in cur.fetchall()}

        cur.execute("SELECT extraction_method, model_name, count(*) as count FROM ai_extractions WHERE case_id = ? GROUP BY extraction_method, model_name", (case_id,))
        methods = [{ "method": r["extraction_method"], "model": r["model_name"], "count": r["count"] } for r in cur.fetchall()]

        return {
            "case_id": case_id,
            "total_extractions": total_extractions,
            "type_breakdown": breakdown,
            "models_used": methods,
            "is_active": True
        }
    finally:
        conn.close()
