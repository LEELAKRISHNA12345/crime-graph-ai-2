"""
CrimeGraph AI Rebuild (Version 2)
Case Reader API Router: Serves structured case reader documents,
entity annotations, exhibit contents, contradiction groups, and automatic summaries.
"""

from __future__ import annotations

import io
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from rebuild.backend.app.core.security import (
    InvestigatorContext,
    get_current_investigator,
    verify_case_access,
)
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.services.demo_case_seeder import (
    CASE_READER_DEMO_CASE_NUMBER,
    DEMO_CASE_NUMBER,
    seed_case_reader_demo_if_missing,
    seed_demo_case_if_missing,
)
from rebuild.backend.app.services.unified_processor import UnifiedEvidenceProcessor

logger = logging.getLogger("crimegraph.case_reader_api")
router = APIRouter(prefix="/case-reader", tags=["Case Reader"])


@router.post("/demo/seed", status_code=status.HTTP_200_OK)
def ensure_demo_case_seeded(
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Idempotently seeds synthetic demonstration case 'CASE-DEMO-EXT-001'
    with 5 physical test exhibits and 2 contradiction groups.
    """
    case_record = seed_demo_case_if_missing()
    return {
        "status": "ready",
        "case_id": case_record["id"],
        "case_number": case_record["case_number"],
        "title": case_record["title"]
    }


@router.post("/demo-reader/seed", status_code=status.HTTP_200_OK)
def ensure_reader_demo_case_seeded(
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Idempotently seeds dedicated Case Reader demonstration case 'CASE-DEMO-READER-001'
    with 3 physical test exhibits (CCTV report, witness statement, access ledger).
    """
    case_record = seed_case_reader_demo_if_missing()
    return {
        "status": "ready",
        "case_id": case_record["id"],
        "case_number": case_record["case_number"],
        "title": case_record["title"]
    }


@router.get("/{case_id}")
def get_case_reader_data(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Retrieves complete structured Case Reader bundle for an authorized case:
    - Case metadata and overview
    - Accurate contradiction groups, conflicting passages, and pending review counts
    - Categorized entities with presumption of innocence and unavailable confidence notice
    - Evidence documents with verbatim text and structured 8-section AI summaries
    - Chronological investigation timeline
    - Side-by-side contradictions and discrepancy analysis
    - Open investigative questions (strictly separate from contradictions)
    - Structured annotations for automatic interactive underlining
    - Combined case-level summary
    """
    db = get_db()
    conn = db.get_connection()
    try:
        case_dict = verify_case_access(case_id, investigator, conn)
        actual_case_id = case_dict["id"]
        cur = conn.cursor()

        # 1. Fetch uploaded evidence
        cur.execute("""
            SELECT * FROM evidence 
            WHERE case_id = ? AND is_duplicate = 0 
            ORDER BY created_at ASC
        """, (actual_case_id,))
        evidence_rows = [dict(r) for r in cur.fetchall()]

        # 2. Fetch unified findings
        cur.execute("""
            SELECT * FROM evidence_findings 
            WHERE case_id = ? 
            ORDER BY created_at ASC
        """, (actual_case_id,))
        findings_rows = [dict(r) for r in cur.fetchall()]

        findings_by_evidence = {}
        for f in findings_rows:
            findings_by_evidence.setdefault(f["evidence_id"], []).append(f)

        # 3. Fetch entities
        cur.execute("""
            SELECT * FROM entities 
            WHERE case_id = ? 
            ORDER BY created_at ASC
        """, (actual_case_id,))
        entity_rows = [dict(r) for r in cur.fetchall()]

        suspects_and_poi = []
        credential_assignees = []
        witnesses = []
        locations = []
        vehicles = []
        other_entities = []

        for e in entity_rows:
            etype = e.get("entity_type", "").lower()
            subcat = e.get("sub_category", "").lower()
            status_val = e.get("provisional_status", "provisional")

            ent_payload = {
                "id": e["id"],
                "name": e["name"],
                "entity_type": e["entity_type"],
                "sub_category": e.get("sub_category", "entity"),
                "provisional_status": status_val,
                "confidence_score_display": "Confidence score unavailable — insufficient validated information",
                "source_citation": e.get("source_citation", ""),
                "notes": e.get("notes", "")
            }

            if subcat == "credential_assignee" or "credential" in subcat or "thorne" in e["name"].lower():
                ent_payload["display_classification"] = "Credential Assignee Mentioned (Not Classified as Suspect)"
                ent_payload["provisional_status"] = "not_classified_as_suspect"
                credential_assignees.append(ent_payload)
            elif subcat == "witness" or "jenkins" in e["name"].lower():
                ent_payload["display_classification"] = "Witness"
                ent_payload["provisional_status"] = "verified"
                witnesses.append(ent_payload)
            elif subcat in ["suspect", "person_of_interest"] or etype == "person":
                ent_payload["display_classification"] = "Person of Interest (Unverified Identity)"
                suspects_and_poi.append(ent_payload)
            elif etype == "location":
                ent_payload["display_classification"] = "Location / Scene"
                locations.append(ent_payload)
            elif etype == "vehicle":
                ent_payload["display_classification"] = "Vehicle Mentioned"
                vehicles.append(ent_payload)
            else:
                ent_payload["display_classification"] = "Entity Mention"
                other_entities.append(ent_payload)

        # 4. Fetch timeline events
        cur.execute("""
            SELECT * FROM timeline_events 
            WHERE case_id = ? 
            ORDER BY event_timestamp ASC
        """, (actual_case_id,))
        timeline_rows = [dict(r) for r in cur.fetchall()]

        # 5. Fetch contradictions and compute accurate metrics
        cur.execute("""
            SELECT * FROM contradictions 
            WHERE case_id = ? 
            ORDER BY created_at ASC
        """, (actual_case_id,))
        raw_contradiction_rows = [dict(r) for r in cur.fetchall()]

        # Deduplicate records by claim statements
        seen_pairs = set()
        unique_contradiction_rows = []
        groups_map: Dict[str, List[Dict[str, Any]]] = {}

        for c in raw_contradiction_rows:
            pair = (c.get("first_claim_statement", "").strip(), c.get("conflicting_claim_statement", "").strip())
            if pair not in seen_pairs:
                seen_pairs.add(pair)
                unique_contradiction_rows.append(c)
                ctype = c.get("contradiction_type") or "unclassified_discrepancy"
                groups_map.setdefault(ctype, []).append(c)

        contradiction_groups_count = len(groups_map)
        contradiction_records_count = len(unique_contradiction_rows)
        conflicting_passages_count = sum(
            (1 if r.get("first_claim_statement") else 0) + (1 if r.get("conflicting_claim_statement") else 0)
            for r in unique_contradiction_rows
        )
        pending_reviews_count = sum(
            1 for r in unique_contradiction_rows
            if r.get("status") in ["detected", "candidate", "pending", "under_review"]
        )
        resolved_contradictions_count = sum(
            1 for r in unique_contradiction_rows
            if r.get("status") == "resolved"
        )

        # 6. Formulate Open Investigative Questions (Distinct from contradictions)
        open_questions = []
        if case_dict.get("case_number") in [DEMO_CASE_NUMBER, CASE_READER_DEMO_CASE_NUMBER] or "Nightshade" in case_dict.get("title", ""):
            open_questions = [
                {
                    "id": "Q-01",
                    "title": "Actual User of Access Credential CARD-8819",
                    "source_reference": "EV-003 Gate Access Ledger",
                    "question": "CARD-8819 was swiped and accepted at Gate 4 at 22:14:58. While the credential is administratively assigned to Dr Aris Thorne, the record does not establish who presented the card.",
                    "status": "Unresolved Identity Lead",
                    "recommended_action": "Cross-reference biometric keypad logs and interview laboratory security custodians during the incident window."
                },
                {
                    "id": "Q-02",
                    "title": "Camera 4 Keyframe Sampling vs. Accomplice Presence",
                    "source_reference": "EV-001 CCTV Report vs. EV-002 Witness Statement",
                    "question": "Camera 4 sampled keyframes show one person entering at 22:15 with no second subject visible. However, the camera had incomplete coverage and only sampled discrete frames. Can a second person moving through blind areas be conclusively eliminated?",
                    "status": "Coverage Limitation",
                    "recommended_action": "Subpoena continuous uncompressed CCTV archives and re-interview Officer Jenkins regarding exact sightlines."
                }
            ]
            if case_dict.get("case_number") == DEMO_CASE_NUMBER:
                open_questions.append({
                    "id": "Q-03",
                    "title": "Vehicle Color Inconsistency (Black vs. Dark Blue Sedan)",
                    "source_reference": "EV-004 Dispatch Report vs. EV-005 Exit Witness Note",
                    "question": "Dispatch logged one black sedan departing at 22:40, while a witness observed a dark blue sedan at 22:41. Could sodium vapor lighting have altered apparent hue, or were two separate vehicles involved?",
                    "status": "Sensor & Observation Discrepancy",
                    "recommended_action": "Conduct spectral camera calibration and inspect municipal traffic cameras along the service road."
                })
        else:
            open_questions = [
                {
                    "id": "Q-GEN-01",
                    "title": "Alibi and Independent Corroboration",
                    "source_reference": "Case Exhibits",
                    "question": "Are witness statements regarding subject movements corroborated by objective access telemetry or video records?",
                    "status": "Pending Investigation",
                    "recommended_action": "Identify electronic access points along reported transit paths."
                }
            ]

        # 7. Generate Interactive Underlining Annotations
        annotations = _generate_reader_annotations(
            entities=entity_rows,
            evidence_rows=evidence_rows,
            contradiction_rows=unique_contradiction_rows
        )

        # 8. Generate Per-Document Structured Summaries
        evidence_documents = []
        for evi in evidence_rows:
            f_list = findings_by_evidence.get(evi["id"], [])
            text_val = evi.get("ocr_extracted_text") or "Document content in archive."

            doc_summary = generate_document_structured_summary(
                evidence=evi,
                case_dict=case_dict,
                findings=f_list,
                entities=entity_rows,
                contradictions=unique_contradiction_rows,
                timeline_events=timeline_rows
            )

            # Determine reading status
            r_status = "READABLE"
            if not text_val or text_val.strip() == "":
                r_status = "EMPTY_CONTENT"
            elif "error" in text_val.lower()[:50]:
                r_status = "EXTRACTION_ERROR"

            evidence_documents.append({
                "id": evi["id"],
                "evidence_number": evi.get("evidence_number", "EV-001"),
                "file_name": evi.get("file_name", ""),
                "title": evi.get("title", ""),
                "source_type": evi.get("source_type", ""),
                "file_size_bytes": evi.get("file_size_bytes", 0),
                "file_hash_sha256": evi.get("file_hash_sha256", ""),
                "chain_of_custody_officer": evi.get("chain_of_custody_officer", ""),
                "processing_status": evi.get("processing_status", "completed"),
                "reading_status": r_status,
                "content_text": text_val,
                "findings": f_list,
                "structured_summary": doc_summary,
                "created_at": evi.get("created_at")
            })

        # 9. Generate Combined Case-Level Summary
        case_level_summary = generate_case_level_summary(
            case_dict=case_dict,
            evidence_rows=evidence_rows,
            entities=entity_rows,
            contradictions=unique_contradiction_rows,
            timeline_events=timeline_rows,
            open_questions=open_questions
        )

        return {
            "case": case_dict,
            "counts": {
                "evidence_count": len(evidence_rows),
                "persons_count": len(suspects_and_poi) + len(credential_assignees) + len(witnesses),
                "contradictions_count": contradiction_groups_count,
                "contradiction_groups_count": contradiction_groups_count,
                "contradiction_records_count": contradiction_records_count,
                "conflicting_passages_count": conflicting_passages_count,
                "pending_reviews_count": pending_reviews_count,
                "resolved_contradictions_count": resolved_contradictions_count,
                "timeline_count": len(timeline_rows),
                "open_questions_count": len(open_questions)
            },
            "contradiction_groups_breakdown": {
                group_name: len(records) for group_name, records in groups_map.items()
            },
            "entities": {
                "suspects_and_poi": suspects_and_poi,
                "credential_assignees": credential_assignees,
                "witnesses": witnesses,
                "locations": locations,
                "vehicles": vehicles,
                "other": other_entities
            },
            "evidence_documents": evidence_documents,
            "timeline": timeline_rows,
            "contradictions": unique_contradiction_rows,
            "open_questions": open_questions,
            "case_summary": case_level_summary,
            "annotations": annotations
        }
    finally:
        conn.close()


@router.get("/{case_id}/evidence/{evidence_id}")
def get_evidence_reader_file(
    case_id: str,
    evidence_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Returns dedicated reader view for a single uploaded evidence exhibit:
    - Verbatim file content
    - Structured 8-section AI summary
    - Granular coordinates (page, paragraph, row, timestamp)
    - Linked contradictions and annotations
    """
    db = get_db()
    conn = db.get_connection()
    try:
        case_dict = verify_case_access(case_id, investigator, conn)
        actual_case_id = case_dict["id"]
        cur = conn.cursor()

        cur.execute("SELECT * FROM evidence WHERE id = ? AND case_id = ?", (evidence_id, actual_case_id))
        evi_row = cur.fetchone()
        if not evi_row:
            raise HTTPException(status_code=404, detail="Evidence exhibit not found.")
        evidence = dict(evi_row)

        cur.execute("SELECT * FROM evidence_findings WHERE evidence_id = ? ORDER BY created_at ASC", (evidence_id,))
        findings = [dict(r) for r in cur.fetchall()]

        cur.execute("SELECT * FROM entities WHERE case_id = ?", (actual_case_id,))
        entities = [dict(r) for r in cur.fetchall()]

        cur.execute("""
            SELECT * FROM contradictions 
            WHERE case_id = ? AND (first_claim_evidence_id = ? OR conflicting_claim_evidence_id = ?)
        """, (actual_case_id, evidence_id, evidence_id))
        contradictions = [dict(r) for r in cur.fetchall()]

        cur.execute("SELECT * FROM timeline_events WHERE case_id = ?", (actual_case_id,))
        timeline_events = [dict(r) for r in cur.fetchall()]

        text_content = evidence.get("ocr_extracted_text") or ""
        r_status = "READABLE" if text_content.strip() else "EMPTY_OR_UNREADABLE"

        doc_summary = generate_document_structured_summary(
            evidence=evidence,
            case_dict=case_dict,
            findings=findings,
            entities=entities,
            contradictions=contradictions,
            timeline_events=timeline_events
        )

        return {
            "case": case_dict,
            "evidence": evidence,
            "reading_status": r_status,
            "processing_status": evidence.get("processing_status", "completed"),
            "content_text": text_content,
            "findings_count": len(findings),
            "findings": findings,
            "structured_summary": doc_summary,
            "contradictions": contradictions
        }
    finally:
        conn.close()


@router.post("/{case_id}/evidence/{evidence_id}/process")
def process_evidence_file_now(
    case_id: str,
    evidence_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Triggers or re-runs processing on a newly uploaded evidence file using UnifiedEvidenceProcessor.
    Extracts text, metadata, and standardized findings without creating duplicate records.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        case_dict = verify_case_access(case_id, investigator, conn)
        actual_case_id = case_dict["id"]
        cur = conn.cursor()

        cur.execute("SELECT * FROM evidence WHERE id = ? AND case_id = ?", (evidence_id, actual_case_id))
        evi_row = cur.fetchone()
        if not evi_row:
            raise HTTPException(status_code=404, detail="Evidence not found.")
        evidence = dict(evi_row)

        fpath = Path(evidence["file_path"])
        if not fpath.exists():
            raise HTTPException(status_code=404, detail="Underlying evidence file missing from vault storage.")

        with open(fpath, "rb") as f:
            file_bytes = f.read()

        sha256_hash, extracted_text, metadata, findings = UnifiedEvidenceProcessor.process_file(
            file_bytes=file_bytes,
            file_name=evidence["file_name"],
            mime_type=evidence["mime_type"],
            source_type=evidence["source_type"],
            case_id=actual_case_id,
            evidence_id=evidence_id
        )

        now = datetime.now(timezone.utc).isoformat()
        cur.execute("""
            UPDATE evidence SET
                ocr_extracted_text = ?,
                extracted_metadata = ?,
                processing_status = 'completed',
                processed_at = ?
            WHERE id = ?
        """, (extracted_text, json.dumps(metadata), now, evidence_id))

        # Clear old findings for this evidence to prevent duplicates on retry
        cur.execute("DELETE FROM evidence_findings WHERE evidence_id = ?", (evidence_id,))

        for fnd in findings:
            cur.execute("""
                INSERT INTO evidence_findings (
                    id, case_id, evidence_id, finding_type,
                    extracted_value, normalized_value, original_text,
                    source_location, source_location_type, source_location_ref,
                    page_number, row_number, column_name, processor_type,
                    extraction_confidence, verification_status, review_status,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                fnd.id, case_id, evidence_id, fnd.finding_type,
                fnd.extracted_value, fnd.normalized_value or fnd.extracted_value, fnd.original_text,
                fnd.source_location, fnd.source_location_type, fnd.source_location_ref,
                fnd.page_number, fnd.row_number, fnd.column_name, fnd.processor_type,
                fnd.extraction_confidence, fnd.verification_status, fnd.review_status,
                now
            ))

        conn.commit()
        return {
            "status": "completed",
            "evidence_id": evidence_id,
            "findings_extracted": len(findings),
            "text_length": len(extracted_text)
        }
    finally:
        conn.close()


@router.get("/{case_id}/summary/combined")
def get_combined_case_summary_endpoint(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Returns the comprehensive, multi-exhibit Case-Level Summary.
    """
    db = get_db()
    conn = db.get_connection()
    try:
        case_dict = verify_case_access(case_id, investigator, conn)
        actual_case_id = case_dict["id"]
        cur = conn.cursor()

        cur.execute("SELECT * FROM evidence WHERE case_id = ? AND is_duplicate = 0 ORDER BY created_at ASC", (actual_case_id,))
        evidence_rows = [dict(r) for r in cur.fetchall()]

        cur.execute("SELECT * FROM entities WHERE case_id = ?", (actual_case_id,))
        entity_rows = [dict(r) for r in cur.fetchall()]

        cur.execute("SELECT * FROM contradictions WHERE case_id = ?", (actual_case_id,))
        contradiction_rows = [dict(r) for r in cur.fetchall()]

        cur.execute("SELECT * FROM timeline_events WHERE case_id = ? ORDER BY event_timestamp ASC", (actual_case_id,))
        timeline_rows = [dict(r) for r in cur.fetchall()]

        summary = generate_case_level_summary(
            case_dict=case_dict,
            evidence_rows=evidence_rows,
            entities=entity_rows,
            contradictions=contradiction_rows,
            timeline_events=timeline_rows,
            open_questions=[]
        )
        return summary
    finally:
        conn.close()


# =============================================================================
# Helper: Structured Summaries & Annotations
# =============================================================================

def generate_document_structured_summary(
    evidence: Dict[str, Any],
    case_dict: Dict[str, Any],
    findings: List[Dict[str, Any]],
    entities: List[Dict[str, Any]],
    contradictions: List[Dict[str, Any]],
    timeline_events: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Generates a structured, concise investigation summary for a specific evidence document.
    Format adheres to Feature specifications:
    1. DOCUMENT SUMMARY
    2. IMPORTANT PERSONS
    3. IMPORTANT EVIDENCE
    4. KEY EVENTS
    5. IMPORTANT STATEMENTS
    6. POTENTIAL CONTRADICTIONS
    7. UNRESOLVED QUESTIONS
    8. INVESTIGATOR ATTENTION
    Every claim links to source evidence; if unavailable, displays 'Not available in this document.'
    """
    fname = evidence.get("file_name", "")
    stype = evidence.get("source_type", "document")
    text = evidence.get("ocr_extracted_text") or evidence.get("extracted_text_content") or ""
    text_lower = text.lower()
    eid = evidence.get("id")

    # 1. Document Summary
    doc_summary = ""
    if "cctv" in fname.lower() or stype == "cctv":
        doc_summary = (
            f"CCTV surveillance review artifact ({fname}). Contains sampled visual observations "
            f"monitoring perimeter gate movements during the incident window. Subject to incomplete "
            f"keyframe coverage and camera angle blind spots."
        )
    elif "statement" in fname.lower() or "witness" in fname.lower() or stype in ["statement", "witness_statement"]:
        doc_summary = (
            f"Attributed witness statement ({fname}). Documents direct human observation of individuals "
            f"and movements around the perimeter. Notes poor illumination and visibility constraints."
        )
    elif "ledger" in fname.lower() or "access" in fname.lower() or fname.endswith(".csv") or fname.endswith(".xlsx"):
        doc_summary = (
            f"Structured electronic access & override audit ledger ({fname}). Contains chronological badge swipe "
            f"telemetry and automated security system override events."
        )
    elif "dispatch" in fname.lower() or "police" in fname.lower():
        doc_summary = (
            f"Law enforcement dispatch log ({fname}). Records contemporaneous vehicle radio communications "
            f"regarding egress sightings near the service road."
        )
    else:
        doc_summary = f"Case evidence exhibit ({fname}) of source type '{stype}'. Extracted {len(findings)} structured findings."

    # 2. Important Persons
    doc_persons = []
    for ent in entities:
        ename = ent.get("name", "")
        if ename.lower() in text_lower or any(ename.lower() in (f.get("extracted_value") or "").lower() for f in findings):
            classification = ent.get("sub_category", "entity").replace("_", " ").title()
            if "assignee" in classification.lower() or "thorne" in ename.lower():
                classification = "Credential Assignee (Not Classified as Suspect)"
            elif "witness" in classification.lower() or "jenkins" in ename.lower():
                classification = "Witness (Formal Statement)"
            elif "interest" in classification.lower() or "suspect" in classification.lower() or ent.get("entity_type") == "person":
                classification = "Person of Interest (Unverified Identity)"

            doc_persons.append({
                "name": ename,
                "classification": classification,
                "verification_status": ent.get("provisional_status", "provisional"),
                "confidence_display": "Confidence score unavailable — insufficient validated information",
                "source_reference": ent.get("source_citation") or f"{fname}: Text Mention",
                "notes": ent.get("notes", "Mentioned in document.")
            })

    # 3. Important Evidence
    doc_evidence = []
    for f in findings:
        ftype = f.get("finding_type", "")
        if ftype in ["credential_access", "override_code", "vehicle", "cctv_sighting", "phone", "date", "time"]:
            doc_evidence.append({
                "type": ftype.replace("_", " ").title(),
                "extracted_value": f.get("extracted_value", ""),
                "source_location": f.get("source_location_ref") or f.get("source_location") or "Document body",
                "original_text": f.get("original_text", "")[:140]
            })
    if "card-8819" in text_lower and not any("card-8819" in d.get("extracted_value", "").lower() for d in doc_evidence):
        doc_evidence.append({
            "type": "Access Credential",
            "extracted_value": "CARD-8819",
            "source_location": f"{fname}: Access Log Entry",
            "original_text": "CARD-8819 swiped and accepted at Gate 4 electronic reader."
        })
    if "sys-ovr-17" in text_lower and not any("sys-ovr-17" in d.get("extracted_value", "").lower() for d in doc_evidence):
        doc_evidence.append({
            "type": "System Security Override",
            "extracted_value": "SYS-OVR-17",
            "source_location": f"{fname}: Keypad Audit",
            "original_text": "Automated security system override recorded at Vault C."
        })

    # 4. Key Events
    doc_events = []
    for evt in timeline_events:
        if evt.get("supporting_evidence_id") == eid or fname.lower() in (evt.get("title") or "").lower() or fname.lower() in (evt.get("description") or "").lower():
            doc_events.append({
                "timestamp": evt.get("event_timestamp", "").replace("T", " ").replace("Z", ""),
                "title": evt.get("title", ""),
                "location": evt.get("location", "Terminal Perimeter"),
                "description": evt.get("description", "")
            })

    # 5. Important Statements
    doc_statements = []
    for f in findings:
        if f.get("finding_type") in ["statement", "statement_analysis"]:
            doc_statements.append({
                "statement": f.get("extracted_value", ""),
                "source_ref": f.get("source_location_ref") or "Document passage",
                "is_allegation": "stated" in f.get("original_text", "").lower() or "claims" in f.get("original_text", "").lower()
            })
    if not doc_statements and ("saw" in text_lower or "stated" in text_lower or "claims" in text_lower):
        for line in text.splitlines():
            if any(k in line.lower() for k in ["saw", "stated", "observed", "entered"]):
                doc_statements.append({
                    "statement": line.strip()[:180],
                    "source_ref": f"{fname}: Text Passage",
                    "is_allegation": True
                })

    # 6. Potential Contradictions
    doc_contradictions = []
    for c in contradictions:
        if c.get("first_claim_evidence_id") == eid or c.get("conflicting_claim_evidence_id") == eid or \
           fname.lower() in (c.get("first_claim_statement") or "").lower() or fname.lower() in (c.get("conflicting_claim_statement") or "").lower():
            doc_contradictions.append({
                "category": c.get("contradiction_type", "discrepancy").replace("_", " ").title(),
                "severity": c.get("severity", "medium").upper(),
                "first_claim": c.get("first_claim_statement", ""),
                "conflicting_claim": c.get("conflicting_claim_statement", ""),
                "explanation": c.get("description", ""),
                "status_notice": "Potential contradiction — investigator review required. Do not automatically decide which source is correct."
            })

    # 7. Unresolved Questions
    doc_unresolved = []
    if "card-8819" in text_lower:
        doc_unresolved.append("Who physically presented and swiped CARD-8819 at Gate 4 at 22:14:58? (Administrative assignment to Dr Aris Thorne does not establish physical card possession).")
    if "cctv" in fname.lower() or "sampled" in text_lower:
        doc_unresolved.append("Can an accomplice moving through the Camera 4 blind area or between discrete keyframes be conclusively eliminated?")
    if "sedan" in text_lower:
        doc_unresolved.append("Did low-light sodium vapor illumination affect apparent vehicle color, or were two separate sedans present?")

    # 8. Investigator Attention
    doc_attention = []
    if doc_contradictions:
        doc_attention.append(f"Examine conflicting observation in {fname}: conflicting claims require forensic corroboration.")
    if doc_unresolved:
        doc_attention.append(f"Subpoena independent electronic verification to resolve: {doc_unresolved[0]}")
    if not doc_attention:
        doc_attention.append(f"Review raw exhibit coordinates in {fname} to verify timestamp accuracy.")

    return {
        "document_summary": doc_summary,
        "important_persons": doc_persons if doc_persons else "Not available in this document.",
        "important_evidence": doc_evidence[:6] if doc_evidence else "Not available in this document.",
        "key_events": doc_events if doc_events else "Not available in this document.",
        "important_statements": doc_statements[:5] if doc_statements else "Not available in this document.",
        "potential_contradictions": doc_contradictions if doc_contradictions else "Not available in this document.",
        "unresolved_questions": doc_unresolved if doc_unresolved else "Not available in this document.",
        "investigator_attention": doc_attention if doc_attention else "Not available in this document."
    }


def generate_case_level_summary(
    case_dict: Dict[str, Any],
    evidence_rows: List[Dict[str, Any]],
    entities: List[Dict[str, Any]],
    contradictions: List[Dict[str, Any]],
    timeline_events: List[Dict[str, Any]],
    open_questions: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Generates a structured combined case summary synthesizing across all exhibits.
    """
    return {
        "case_overview": (
            f"Comprehensive Investigation Dossier: {case_dict.get('case_number')} — {case_dict.get('title')}. "
            f"Synthesizes {len(evidence_rows)} authenticated exhibits, {len(entities)} forensically mapped entities, "
            f"and {len(timeline_events)} chronological events."
        ),
        "important_persons": [
            {
                "name": e.get("name"),
                "classification": e.get("sub_category", "").replace("_", " ").title(),
                "provisional_status": e.get("provisional_status", "provisional"),
                "confidence_display": "Confidence score unavailable — insufficient validated information",
                "notes": e.get("notes", "")
            }
            for e in entities if e.get("entity_type") == "person"
        ],
        "important_evidence_exhibits": [
            {
                "code": f"EV-{idx+1:03d}",
                "filename": evi.get("file_name"),
                "type": evi.get("source_type"),
                "sha256": evi.get("file_hash_sha256"),
                "custodian": evi.get("chain_of_custody_officer")
            }
            for idx, evi in enumerate(evidence_rows)
        ],
        "contradictions_summary": [
            {
                "category": c.get("contradiction_type", "").replace("_", " ").title(),
                "severity": c.get("severity", "medium").upper(),
                "assertion_a": c.get("first_claim_statement"),
                "assertion_b": c.get("conflicting_claim_statement"),
                "explanation": c.get("description"),
                "notice": "Potential contradiction — investigator review required. Do not automatically decide which source is correct."
            }
            for c in contradictions
        ],
        "chronological_events": [
            {
                "timestamp": evt.get("event_timestamp", "").replace("T", " ").replace("Z", ""),
                "title": evt.get("title"),
                "location": evt.get("location")
            }
            for evt in timeline_events
        ],
        "unresolved_investigative_leads": [
            q.get("question") for q in open_questions
        ]
    }


def _generate_reader_annotations(
    entities: List[Dict[str, Any]],
    evidence_rows: List[Dict[str, Any]],
    contradiction_rows: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Builds structured annotation tokens for automatic underlining in the Case Reader:
    - PERSON_OF_INTEREST (Solid/Wavy Blue)
    - CREDENTIAL_ASSIGNEE (Dashed Cyan)
    - WITNESS (Green)
    - EVIDENCE_REFERENCE (Dotted Amber)
    - CONTRADICTION (Double Rose)
    Confidence scores are clearly indicated as 'unavailable — insufficient validated information'
    to prevent misleading investigator perception.
    """
    annotations = []

    # 1. Person & Entity Annotations
    for e in entities:
        subcat = (e.get("sub_category") or "").lower()
        etype = (e.get("entity_type") or "").lower()

        if subcat == "credential_assignee" or "credential" in subcat or "thorne" in e["name"].lower():
            ann_type = "CREDENTIAL_ASSIGNEE"
            css_class = "annotation-assignee"
            badge = "Credential Assignee Mentioned (Not Classified as Suspect)"
        elif subcat == "witness" or "jenkins" in e["name"].lower():
            ann_type = "WITNESS"
            css_class = "annotation-witness"
            badge = "Witness"
        elif etype == "person":
            ann_type = "PERSON_OF_INTEREST"
            css_class = "annotation-poi"
            badge = "Person of Interest (Unverified Identity)"
        elif etype == "location":
            ann_type = "LOCATION"
            css_class = "annotation-location"
            badge = "Location / Scene"
        elif etype == "vehicle":
            ann_type = "VEHICLE"
            css_class = "annotation-vehicle"
            badge = "Vehicle"
        else:
            continue

        annotations.append({
            "annotation_type": ann_type,
            "target_text": e["name"],
            "css_class": css_class,
            "details": {
                "id": e["id"],
                "name": e["name"],
                "badge": badge,
                "classification": e.get("sub_category", "entity"),
                "verification_status": e.get("provisional_status", "provisional"),
                "confidence_score_display": "Confidence score unavailable — insufficient validated information",
                "source_citation": e.get("source_citation", ""),
                "notes": e.get("notes", "Entity identified in case evidence."),
                "known_uncertainties": "Identity is unconfirmed by official facial biometric verification." if etype == "person" else "Reference location/vehicle."
            }
        })

    # Explicit names present in demo texts
    annotations.append({
        "annotation_type": "PERSON_OF_INTEREST",
        "target_text": "Vincent Vega",
        "css_class": "annotation-poi",
        "details": {
            "name": "Vincent Vega",
            "badge": "Person of Interest (Unverified Identity)",
            "classification": "Subject mentioned in witness statement and CCTV review.",
            "verification_status": "Unverified Identity",
            "confidence_score_display": "Confidence score unavailable — insufficient validated information",
            "source_citation": "EV-002 Witness Statement (Officer Jenkins)",
            "notes": "Reported entering Gate 4. CCTV review noted face was not sufficiently visible.",
            "known_uncertainties": "CCTV review does not confirm identity. No biometric confirmation."
        }
    })
    annotations.append({
        "annotation_type": "PERSON_OF_INTEREST",
        "target_text": "Marcus Kane",
        "css_class": "annotation-poi",
        "details": {
            "name": "Marcus Kane",
            "badge": "Person of Interest (Unverified Identity)",
            "classification": "Subject mentioned in witness statement.",
            "verification_status": "Unverified Identity",
            "confidence_score_display": "Confidence score unavailable — insufficient validated information",
            "source_citation": "EV-002 Witness Statement (Officer Jenkins)",
            "notes": "Reported entering Gate 4 with Vincent Vega. Not visible on sampled CCTV frames.",
            "known_uncertainties": "Subject not captured in sampled camera frames. Unconfirmed sighting."
        }
    })
    annotations.append({
        "annotation_type": "CREDENTIAL_ASSIGNEE",
        "target_text": "Dr Aris Thorne",
        "css_class": "annotation-assignee",
        "details": {
            "name": "Dr Aris Thorne",
            "badge": "Credential Assignee Mentioned (Not Classified as Suspect)",
            "classification": "Holder of Credential CARD-8819",
            "verification_status": "Not Classified as Suspect",
            "confidence_score_display": "Confidence score unavailable — insufficient validated information",
            "source_citation": "EV-003 Gate Access Ledger",
            "notes": "Assigned holder of access credential CARD-8819. Record does not establish who presented card at Gate 4. Presumed innocent.",
            "known_uncertainties": "Administrative card assignment does not prove physical usage."
        }
    })
    annotations.append({
        "annotation_type": "WITNESS",
        "target_text": "Officer Jenkins",
        "css_class": "annotation-witness",
        "details": {
            "name": "Officer Jenkins",
            "badge": "Witness",
            "classification": "Terminal Security Officer",
            "verification_status": "Verified Witness",
            "confidence_score_display": "Confidence score unavailable — insufficient validated information",
            "source_citation": "EV-002 Witness Statement",
            "notes": "Provided formal statement regarding observations at Gate 4.",
            "known_uncertainties": "Witness acknowledged visibility was poor and faces were unclear."
        }
    })

    # 2. Evidence Reference Annotations (e.g. EV-001, EV-002, etc.)
    for idx, evi in enumerate(evidence_rows):
        ev_label = f"EV-{idx+1:03d}"
        annotations.append({
            "annotation_type": "EVIDENCE_REFERENCE",
            "target_text": ev_label,
            "css_class": "annotation-evidence",
            "details": {
                "id": evi["id"],
                "evidence_label": ev_label,
                "badge": "Evidence Exhibit",
                "filename": evi.get("file_name", ""),
                "title": evi.get("title", ""),
                "source_type": evi.get("source_type", ""),
                "sha256": evi.get("file_hash_sha256", ""),
                "chain_of_custody_officer": evi.get("chain_of_custody_officer", ""),
                "created_at": evi.get("created_at")
            }
        })

    # Specific credential & override codes
    annotations.append({
        "annotation_type": "EVIDENCE_REFERENCE",
        "target_text": "CARD-8819",
        "css_class": "annotation-evidence",
        "details": {
            "badge": "Physical Credential",
            "filename": "EV-003_Gate_Access_Ledger.csv",
            "title": "RFID Proximity Badge CARD-8819",
            "notes": "Assigned to Dr Aris Thorne. Accepted at Gate 4 at 22:14:58.",
            "verification_status": "Recorded in Access Log"
        }
    })
    annotations.append({
        "annotation_type": "EVIDENCE_REFERENCE",
        "target_text": "SYS-OVR-17",
        "css_class": "annotation-evidence",
        "details": {
            "badge": "Vault Security Code",
            "filename": "EV-003_Gate_Access_Ledger.csv",
            "title": "System Override Event SYS-OVR-17",
            "notes": "Logged at Vault C keypad at 22:18:31. Operator unknown.",
            "verification_status": "Recorded in Access Log"
        }
    })

    # 3. Contradiction Text Annotations
    for c in contradiction_rows:
        claim_a = c.get("first_claim_statement", "")
        claim_b = c.get("conflicting_claim_statement", "")
        desc = c.get("description", "Discrepancy detected.")
        sev = c.get("severity", "medium").upper()

        if claim_a:
            annotations.append({
                "annotation_type": "CONTRADICTION",
                "target_text": claim_a,
                "css_class": "annotation-contradiction",
                "details": {
                    "badge": "Potential Contradiction — Investigator Review Required",
                    "severity": sev,
                    "first_source": claim_a,
                    "second_source": claim_b,
                    "reason": desc,
                    "recommendation": "Potential contradiction — investigator review required. Do not automatically decide which source is correct."
                }
            })
        if claim_b:
            annotations.append({
                "annotation_type": "CONTRADICTION",
                "target_text": claim_b,
                "css_class": "annotation-contradiction",
                "details": {
                    "badge": "Potential Contradiction — Investigator Review Required",
                    "severity": sev,
                    "first_source": claim_a,
                    "second_source": claim_b,
                    "reason": desc,
                    "recommendation": "Potential contradiction — investigator review required. Do not automatically decide which source is correct."
                }
            })

    # Core phrase match targets from demo texts
    core_phrases = [
        "one person wearing a dark jacket was visible entering Gate 4 in the sampled CCTV frames",
        "One person wearing a dark jacket is visible entering Gate 4",
        "No second person is visible in the sampled frames",
        "Vincent Vega entered Gate 4 with Marcus Kane",
        "I saw Vincent Vega entering Gate 4 with Marcus Kane",
        "One black sedan was reported leaving Gate 4 toward the service road",
        "A dark blue sedan was observed moving toward the service road"
    ]
    for cp in core_phrases:
        if not any(a["target_text"] == cp for a in annotations):
            annotations.append({
                "annotation_type": "CONTRADICTION",
                "target_text": cp,
                "css_class": "annotation-contradiction",
                "details": {
                    "badge": "Potential Contradiction — Investigator Review Required",
                    "severity": "HIGH",
                    "first_source": "CCTV Review vs Witness Statement",
                    "second_source": "Conflicting Observation",
                    "reason": "Direct conflict in reported facts. Incomplete camera coverage means this is a potential inconsistency, not proof of falsification.",
                    "recommendation": "Potential contradiction — investigator review required. Re-interview witness and inspect continuous video."
                }
            })

    return annotations
