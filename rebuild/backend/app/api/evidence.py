"""
CrimeGraph AI Rebuild (Version 2)
Module 2 — Evidence Hub & Automatic Post-Ingestion Intelligence API.

Provides evidence upload, processing, unified findings retrieval, source traceability,
processing status, cross-evidence search, and investigator review stations.
Enforces case-level authorization and database connection safety.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel, Field

from rebuild.backend.app.core.config import get_settings
from rebuild.backend.app.core.security import (
    InvestigatorContext,
    get_current_investigator,
    log_audit_trail,
    verify_case_access,
)
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.services.evidence_processor import EvidenceProcessor
from rebuild.backend.app.services.super_brain_engine import get_super_brain
from rebuild.backend.app.services.unified_processor import (
    EvidenceNormalizer,
    UnifiedEvidenceProcessor,
    UnifiedFinding,
)

logger = logging.getLogger("crimegraph.evidence_api")
router = APIRouter(prefix="/evidence", tags=["Evidence Hub & Intelligence"])
settings = get_settings()


class ReviewFindingPayload(BaseModel):
    action: str = Field(..., description="approve, correct, reject, mark_uncertain")
    reviewed_value: Optional[str] = Field(None, description="Corrected value if action is correct")
    reason: Optional[str] = Field(None, description="Investigator rationale for correction or rejection")


@router.post("/upload", status_code=status.HTTP_201_CREATED)
def upload_evidence(
    case_id: str = Form(...),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    source_type: str = Form("document"),
    chain_of_custody_officer: str = Form("Inspector E. Vance"),
    collection_date: Optional[str] = Form(None),
    file: UploadFile = File(...),
    investigator: InvestigatorContext = Depends(get_current_investigator),
):
    """
    CRITICAL FEATURE: AUTOMATIC POST-INGESTION INTELLIGENCE
    Immediately upon evidence ingestion:
    1. Validates case access and pristine preservation.
    2. Calculates cryptographic SHA-256 digest and checks duplicates.
    3. Multi-format Evidence Intelligence Processor extracts text, EXIF, audio/video timecodes.
    4. Generates standardized, source-anchored Evidence Findings.
    5. AUTOMATICALLY triggers Super Brain to update the Knowledge Graph, Timeline,
       Contradiction Audits, and Competing Hypotheses without requiring manual steps.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        case = verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        if case["status"] == "closed":
            raise HTTPException(
                status_code=400,
                detail="Cannot add evidence to a closed case. Please reopen the case first."
            )

        # Read bytes safely
        if hasattr(file, "file") and hasattr(file.file, "read"):
            file_bytes = file.file.read()
        elif hasattr(file, "read"):
            file_bytes = file.read()
        else:
            file_bytes = b""

        if len(file_bytes) > settings.MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds maximum allowed upload size of {settings.MAX_UPLOAD_SIZE_BYTES // (1024*1024)}MB."
            )

        # 1. Process Multi-Format Evidence and generate Findings
        sha256_hash, extracted_text, extracted_meta, findings = EvidenceProcessor.process_file(
            file_bytes=file_bytes,
            file_name=file.filename or "unknown_evidence",
            mime_type=file.content_type or "application/octet-stream",
            source_type=source_type
        )

        # Duplicate check per case
        cur.execute(
            "SELECT id, evidence_number, title FROM evidence WHERE case_id = ? AND file_hash_sha256 = ?",
            (case_id, sha256_hash)
        )
        duplicate_match = cur.fetchone()
        is_duplicate = duplicate_match is not None
        duplicate_of_id = duplicate_match["id"] if duplicate_match else None

        # Generate sequential evidence number
        cur.execute("SELECT count(*) as count FROM evidence WHERE case_id = ?", (case_id,))
        next_seq = cur.fetchone()["count"] + 1
        evidence_number = f"EV-{next_seq:03d}"

        # Save to storage vault
        case_storage_dir = settings.EVIDENCE_DIR / case_id
        case_storage_dir.mkdir(parents=True, exist_ok=True)
        safe_filename = f"{sha256_hash[:12]}_{file.filename}"
        saved_file_path = case_storage_dir / safe_filename
        with open(saved_file_path, "wb") as f:
            f.write(file_bytes)

        evidence_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        processing_status = "processed" if not is_duplicate else "duplicate_flagged"

        safe_description = description if isinstance(description, str) else ""
        safe_chain = chain_of_custody_officer if isinstance(chain_of_custody_officer, str) else investigator.full_name
        safe_collection_date = collection_date if isinstance(collection_date, str) else now

        # Insert evidence record
        cur.execute("""
            INSERT INTO evidence (
                id, case_id, evidence_number, title, description,
                file_name, file_path, file_size_bytes, mime_type, file_hash_sha256,
                source_type, chain_of_custody_officer, collection_date,
                processing_status, ocr_extracted_text, extracted_metadata,
                is_duplicate, duplicate_of_id, uploaded_by, created_at, processed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            evidence_id, case_id, evidence_number, title, safe_description,
            file.filename or "unknown", str(saved_file_path), len(file_bytes),
            file.content_type or "application/octet-stream", sha256_hash, source_type,
            safe_chain, safe_collection_date, processing_status, extracted_text,
            json.dumps(extracted_meta), 1 if is_duplicate else 0, duplicate_of_id,
            investigator.full_name, now, now,
        ))

        # Insert processing job record
        job_id = str(uuid.uuid4())
        processor_type = UnifiedEvidenceProcessor.select_processor_type(file.filename or "", file.content_type or "", source_type)
        cur.execute("""
            INSERT INTO processing_jobs (
                id, case_id, evidence_id, job_type, processor_type, status,
                processing_version, retry_count, input_file_name, input_file_size,
                findings_count, started_at, completed_at, created_at
            ) VALUES (?, ?, ?, ?, ?, 'completed', '2.1-unified', 0, ?, ?, ?, ?, ?, ?)
        """, (
            job_id, case_id, evidence_id, f"unified_{processor_type}", processor_type,
            file.filename or "unknown", len(file_bytes), len(findings), now, now, now
        ))

        # Insert granular evidence findings with safe normalization and source traceability
        clean_file_ref = EvidenceNormalizer.normalize_file_ref(str(saved_file_path))
        for fnd in findings:
            source_loc = fnd.source_location or f"{fnd.source_location_type}: {fnd.source_location_ref}"
            cur.execute("""
                INSERT INTO evidence_findings (
                    id, case_id, evidence_id, processing_job_id, processor_type,
                    finding_type, extracted_value, normalized_value, original_text,
                    source_location, source_location_type, source_location_ref,
                    start_timestamp, end_timestamp, page_number, frame_reference,
                    timestamp_offset_seconds, row_number, column_name, bounding_box,
                    file_reference, processing_method, processing_version,
                    extraction_status, traceability_status, review_status, normalization_status,
                    extraction_confidence, verification_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                fnd.id, case_id, evidence_id, job_id, processor_type,
                fnd.finding_type, fnd.extracted_value, fnd.normalized_value, fnd.original_text,
                source_loc, fnd.source_location_type, fnd.source_location_ref,
                getattr(fnd, "start_timestamp", None), getattr(fnd, "end_timestamp", None),
                fnd.page_number, getattr(fnd, "frame_reference", None),
                fnd.timestamp_offset_seconds, fnd.row_number, fnd.column_name,
                json.dumps(getattr(fnd, "bounding_box", {}) or {}),
                clean_file_ref, fnd.processing_method, "2.1-unified",
                getattr(fnd, "extraction_status", "success"),
                getattr(fnd, "traceability_status", "complete"),
                getattr(fnd, "review_status", "provisional"),
                getattr(fnd, "normalization_status", "normalized"),
                fnd.extraction_confidence, fnd.verification_status, now
            ))

        conn.commit()
    finally:
        conn.close()

    # 2. AUTOMATIC POST-INGESTION INTELLIGENCE TRIGGER
    # Immediately executes Super Brain intelligence extraction and graph synthesis
    brain = get_super_brain()
    brain_result = brain.analyze_case(case_id=case_id, trigger_type="automatic_post_ingestion")

    log_audit_trail(
        action="evidence_uploaded_and_auto_analyzed",
        entity_affected="evidence",
        case_id=case_id,
        record_id=evidence_id,
        new_state={
            "evidence_number": evidence_number,
            "sha256": sha256_hash,
            "findings_count": len(findings),
            "auto_analysis": brain_result
        },
        user=investigator,
    )

    return {
        "evidence_id": evidence_id,
        "case_id": case_id,
        "evidence_number": evidence_number,
        "title": title,
        "sha256_hash": sha256_hash,
        "file_hash_sha256": sha256_hash,
        "source_type": source_type,
        "is_duplicate": is_duplicate,
        "processing_status": processing_status,
        "findings_extracted_count": len(findings),
        "auto_intelligence": brain_result,
        "message": "Evidence ingested and Automatic Post-Ingestion Intelligence updated immediately."
    }


@router.get("/case/{case_id}")
def list_case_evidence(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Retrieves all evidence artifacts associated with a case."""
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        cur.execute("SELECT * FROM evidence WHERE case_id = ? ORDER BY created_at ASC", (case_id,))
        rows = cur.fetchall()

        items = []
        for r in rows:
            d = dict(r)
            if d.get("extracted_metadata"):
                try:
                    d["extracted_metadata"] = json.loads(d["extracted_metadata"])
                except Exception:
                    pass
            d["is_duplicate"] = bool(d["is_duplicate"])
            items.append(d)

        return {"evidence": items, "total": len(items)}
    finally:
        conn.close()


@router.get("/case/{case_id}/findings")
def list_case_findings(
    case_id: str,
    finding_type: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Retrieves granular findings with page and timestamp source citations."""
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        query = "SELECT * FROM evidence_findings WHERE case_id = ?"
        params: List[Any] = [case_id]

        safe_finding_type = finding_type if isinstance(finding_type, str) else None
        safe_verification_status = verification_status if isinstance(verification_status, str) else None

        if safe_finding_type:
            query += " AND finding_type = ?"
            params.append(safe_finding_type)
        if safe_verification_status:
            query += " AND verification_status = ?"
            params.append(safe_verification_status)

        query += " ORDER BY created_at DESC"
        cur.execute(query, tuple(params))
        rows = [dict(r) for r in cur.fetchall()]

        return {"findings": rows, "total": len(rows)}
    finally:
        conn.close()


@router.post("/findings/{finding_id}/review")
def review_finding(
    finding_id: str,
    payload: ReviewFindingPayload,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Investigator Review Station:
    Approve, Correct, Reject, or Mark Uncertain without destructively erasing original AI finding.
    """
    valid_actions = ["approve", "correct", "reject", "mark_uncertain"]
    if payload.action not in valid_actions:
        raise HTTPException(status_code=400, detail=f"Invalid action '{payload.action}'. Must be one of {valid_actions}")

    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()

        cur.execute("SELECT * FROM evidence_findings WHERE id = ?", (finding_id,))
        fnd = cur.fetchone()
        if not fnd:
            raise HTTPException(status_code=404, detail="Finding not found.")

        # Check case authorization
        verify_case_access(fnd["case_id"], investigator, conn)

        now = datetime.now(timezone.utc).isoformat()
        status_map = {
            "approve": "approved",
            "correct": "corrected",
            "reject": "rejected",
            "mark_uncertain": "uncertain"
        }
        new_status = status_map[payload.action]
        updated_val = payload.reviewed_value if payload.action == "correct" and payload.reviewed_value else fnd["extracted_value"]

        # Update finding
        cur.execute("""
            UPDATE evidence_findings SET
                verification_status = ?,
                extracted_value = ?,
                investigator_notes = ?
            WHERE id = ?
        """, (new_status, updated_val, payload.reason, finding_id))

        # Log review record
        review_id = str(uuid.uuid4())
        cur.execute("""
            INSERT INTO evidence_reviews (
                id, finding_id, evidence_id, case_id, reviewer_name,
                badge_number, review_action, original_value, reviewed_value,
                reason, reviewed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            review_id, finding_id, fnd["evidence_id"], fnd["case_id"],
            investigator.full_name, investigator.badge_number, payload.action,
            fnd["extracted_value"], updated_val, payload.reason, now
        ))

        conn.commit()

        return {
            "finding_id": finding_id,
            "action": payload.action,
            "new_status": new_status,
            "extracted_value": updated_val,
            "reviewed_by": investigator.full_name,
            "reviewed_at": now
        }
    finally:
        conn.close()


@router.get("/search")
def cross_evidence_search(
    query: str = Query(..., min_length=1),
    case_id: Optional[str] = Query(None),
    finding_type: Optional[str] = Query(None),
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Cross-Evidence Search Engine:
    Searches across all extracted findings, source pages, video timecodes, and original text.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        if case_id:
            verify_case_access(case_id, investigator, conn)

        cur = conn.cursor()

        sql = """
            SELECT f.*, e.file_name, e.evidence_number, e.source_type
            FROM evidence_findings f
            JOIN evidence e ON f.evidence_id = e.id
            WHERE (f.extracted_value LIKE ? OR f.original_text LIKE ? OR f.source_location_ref LIKE ?)
        """
        q_param = f"%{query}%"
        params: List[Any] = [q_param, q_param, q_param]

        if case_id:
            sql += " AND f.case_id = ?"
            params.append(case_id)
        if finding_type:
            sql += " AND f.finding_type = ?"
            params.append(finding_type)

        sql += " ORDER BY f.created_at DESC LIMIT 50"

        cur.execute(sql, tuple(params))
        matches = [dict(r) for r in cur.fetchall()]

        return {
            "query": query,
            "total_matches": len(matches),
            "results": matches
        }
    finally:
        conn.close()


# =============================================================================
# Feature 3: Unified Evidence Processor Extended Endpoints
# =============================================================================

@router.get("/case/{case_id}/unified-findings")
def list_case_unified_findings(
    case_id: str,
    finding_type: Optional[str] = Query(None),
    processor_type: Optional[str] = Query(None),
    extraction_status: Optional[str] = Query(None),
    review_status: Optional[str] = Query(None),
    normalization_status: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Feature 3: Retrieves unified evidence findings across a case with rich filtering
    and source traceability attributes.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        sql = """
            SELECT f.*, e.file_name, e.evidence_number, e.source_type as evidence_source_type
            FROM evidence_findings f
            JOIN evidence e ON f.evidence_id = e.id
            WHERE f.case_id = ?
        """
        params: List[Any] = [case_id]

        safe_finding_type = finding_type if isinstance(finding_type, str) else None
        safe_processor_type = processor_type if isinstance(processor_type, str) else None
        safe_extraction_status = extraction_status if isinstance(extraction_status, str) else None
        safe_review_status = review_status if isinstance(review_status, str) else None
        safe_normalization_status = normalization_status if isinstance(normalization_status, str) else None
        safe_limit = limit if isinstance(limit, int) else 100
        safe_offset = offset if isinstance(offset, int) else 0

        if safe_finding_type:
            sql += " AND f.finding_type = ?"
            params.append(safe_finding_type)
        if safe_processor_type:
            sql += " AND f.processor_type = ?"
            params.append(safe_processor_type)
        if safe_extraction_status:
            sql += " AND f.extraction_status = ?"
            params.append(safe_extraction_status)
        if safe_review_status:
            sql += " AND f.review_status = ?"
            params.append(safe_review_status)
        if safe_normalization_status:
            sql += " AND f.normalization_status = ?"
            params.append(safe_normalization_status)

        sql += " ORDER BY f.created_at DESC LIMIT ? OFFSET ?"
        params.extend([safe_limit, safe_offset])

        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

        results = []
        for r in rows:
            d = dict(r)
            if d.get("bounding_box"):
                try:
                    d["bounding_box"] = json.loads(d["bounding_box"])
                except Exception:
                    pass
            results.append(d)

        cur.execute("SELECT count(*) as count FROM evidence_findings WHERE case_id = ?", (case_id,))
        total = cur.fetchone()["count"]

        return {
            "case_id": case_id,
            "total": total,
            "limit": safe_limit,
            "offset": safe_offset,
            "findings": results
        }
    finally:
        conn.close()


@router.get("/{evidence_id}/unified-findings")
def get_evidence_unified_findings(
    evidence_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Feature 3: Retrieves all unified findings associated with a specific evidence item.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, case_id, file_name, evidence_number, source_type FROM evidence WHERE id = ?", (evidence_id,))
        evi = cur.fetchone()
        if not evi:
            raise HTTPException(status_code=404, detail="Evidence not found.")

        verify_case_access(evi["case_id"], investigator, conn)

        cur.execute("SELECT * FROM evidence_findings WHERE evidence_id = ? ORDER BY created_at ASC", (evidence_id,))
        rows = cur.fetchall()

        findings = []
        for r in rows:
            d = dict(r)
            if d.get("bounding_box"):
                try:
                    d["bounding_box"] = json.loads(d["bounding_box"])
                except Exception:
                    pass
            findings.append(d)

        return {
            "evidence_id": evidence_id,
            "case_id": evi["case_id"],
            "file_name": evi["file_name"],
            "evidence_number": evi["evidence_number"],
            "total_findings": len(findings),
            "findings": findings
        }
    finally:
        conn.close()


@router.get("/findings/{finding_id}/source")
def get_finding_source_information(
    finding_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Feature 3: Retrieves complete source traceability information for an evidence finding.
    Enables investigator to navigate directly to the page, frame, row/column, or timecode.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        sql = """
            SELECT f.*, e.evidence_number, e.file_name, e.file_path, e.file_hash_sha256,
                   e.source_type as evidence_source_type, e.chain_of_custody_officer, e.collection_date
            FROM evidence_findings f
            JOIN evidence e ON f.evidence_id = e.id
            WHERE f.id = ?
        """
        cur.execute(sql, (finding_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Finding not found.")

        verify_case_access(row["case_id"], investigator, conn)

        res = dict(row)
        res["finding_id"] = res["id"]
        if res.get("bounding_box"):
            try:
                res["bounding_box"] = json.loads(res["bounding_box"])
            except Exception:
                pass

        res["is_traceable"] = bool(res.get("source_location_ref") and res.get("source_location_type") != "untraceable")
        return res
    finally:
        conn.close()


@router.get("/{evidence_id}/processing-status")
def get_evidence_processing_status(
    evidence_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Feature 3: Retrieves processing job records, retry count, normalization breakdown,
    and current status for an evidence item.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, case_id, file_name, processing_status, file_hash_sha256, created_at, processed_at FROM evidence WHERE id = ?", (evidence_id,))
        evi = cur.fetchone()
        if not evi:
            raise HTTPException(status_code=404, detail="Evidence not found.")

        verify_case_access(evi["case_id"], investigator, conn)

        # Get latest processing job
        cur.execute("SELECT * FROM processing_jobs WHERE evidence_id = ? ORDER BY created_at DESC LIMIT 1", (evidence_id,))
        latest_job = cur.fetchone()

        # Get finding type and normalization breakdown
        cur.execute("SELECT finding_type, count(*) as count FROM evidence_findings WHERE evidence_id = ? GROUP BY finding_type", (evidence_id,))
        type_counts = {r["finding_type"]: r["count"] for r in cur.fetchall()}

        cur.execute("SELECT normalization_status, count(*) as count FROM evidence_findings WHERE evidence_id = ? GROUP BY normalization_status", (evidence_id,))
        norm_counts = {r["normalization_status"]: r["count"] for r in cur.fetchall()}

        cur.execute("SELECT count(*) as count FROM evidence_findings WHERE evidence_id = ?", (evidence_id,))
        total_findings = cur.fetchone()["count"]

        return {
            "evidence_id": evidence_id,
            "case_id": evi["case_id"],
            "file_name": evi["file_name"],
            "processing_status": evi["processing_status"],
            "file_hash_sha256": evi["file_hash_sha256"],
            "latest_job": dict(latest_job) if latest_job else None,
            "total_findings": total_findings,
            "finding_type_breakdown": type_counts,
            "normalization_breakdown": norm_counts,
        }
    finally:
        conn.close()


@router.get("/case/{case_id}/processing-errors")
def list_case_processing_errors(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Feature 3: Retrieves all processing errors and failed jobs for a case.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        verify_case_access(case_id, investigator, conn)
        cur = conn.cursor()

        sql = """
            SELECT j.*, e.file_name, e.evidence_number
            FROM processing_jobs j
            JOIN evidence e ON j.evidence_id = e.id
            WHERE j.case_id = ? AND (j.status = 'failed' OR j.error_message IS NOT NULL)
            ORDER BY j.created_at DESC
        """
        cur.execute(sql, (case_id,))
        rows = [dict(r) for r in cur.fetchall()]

        return {
            "case_id": case_id,
            "total_errors": len(rows),
            "failed_jobs": rows
        }
    finally:
        conn.close()


@router.post("/{evidence_id}/reprocess")
def reprocess_evidence_item(
    evidence_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Feature 3: Reprocesses an existing evidence file with versioning,
    retry tracking, and duplicate prevention.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM evidence WHERE id = ?", (evidence_id,))
        evi = cur.fetchone()
        if not evi:
            raise HTTPException(status_code=404, detail="Evidence not found.")

        verify_case_access(evi["case_id"], investigator, conn)

        saved_path = Path(evi["file_path"])
        if not saved_path.exists():
            raise HTTPException(status_code=404, detail="Original evidence file missing from vault storage.")

        with open(saved_path, "rb") as f:
            file_bytes = f.read()

        # Reprocess using UnifiedEvidenceProcessor
        result = UnifiedEvidenceProcessor.execute_and_persist(
            case_id=evi["case_id"],
            evidence_id=evidence_id,
            file_bytes=file_bytes,
            file_name=evi["file_name"],
            file_path=str(saved_path),
            mime_type=evi["mime_type"],
            source_type=evi["source_type"],
            db_conn=conn,
            is_retry=True
        )

        conn.commit()

        log_audit_trail(
            action="evidence_reprocessed",
            entity_affected="evidence",
            case_id=evi["case_id"],
            record_id=evidence_id,
            new_state=result,
            user=investigator
        )

        return {
            "evidence_id": evidence_id,
            "status": result.get("status"),
            "job_id": result.get("job_id"),
            "findings_count": result.get("findings_count", 0),
            "retry_count": result.get("retry_count", 1),
            "message": "Evidence reprocessed successfully through Unified Evidence Processor."
        }
    finally:
        conn.close()
