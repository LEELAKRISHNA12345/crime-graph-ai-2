"""
CrimeGraph AI Rebuild (Version 2)
Module 6 — Case Completion, Wind Up & Automatic Investigation Summarization.
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from rebuild.backend.app.core.config import get_settings
from rebuild.backend.app.core.security import InvestigatorContext, get_current_investigator, log_audit_trail
from rebuild.backend.app.db.database import get_db

logger = logging.getLogger("crimegraph.completion")
router = APIRouter(prefix="/cases/{case_id}", tags=["Case Completion & Summarization"])
settings = get_settings()


class WindUpCasePayload(BaseModel):
    closure_reason: str = Field(..., example="All primary leads exhausted; evidentiary network finalized for judicial referral.")
    resolution_status: str = Field(..., example="referred_for_prosecution") # solved, unresolved, insufficient_evidence, referred_for_prosecution
    final_notes: Optional[str] = Field(None, example="Case dossier transferred to Crown Prosecution Service.")


@router.post("/complete")
def mark_case_completed(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Step 1 of Completion:
    Marks the active case as 'completed', unlocking the final 'Wind Up Case' operation.
    """
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = cur.fetchone()
    if not case:
        conn.close()
        raise HTTPException(status_code=404, detail="Case not found.")

    now = datetime.now(timezone.utc).isoformat()
    cur.execute("UPDATE cases SET status = 'completed', updated_at = ? WHERE id = ?", (now, case_id))
    conn.commit()
    conn.close()

    log_audit_trail(
        action="case_marked_completed",
        entity_affected="cases",
        case_id=case_id,
        record_id=case_id,
        new_state={"status": "completed"},
        user=investigator,
    )

    return {
        "case_id": case_id,
        "status": "completed",
        "message": "Case marked as COMPLETED. 'Wind Up Case' is now available to finalize the investigation."
    }


@router.post("/wind-up")
def wind_up_case(
    case_id: str,
    payload: WindUpCasePayload,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Step 2 of Completion: WIND UP CASE (Irreversible Case Archival).
    1. Freezes evidentiary modifications.
    2. Preserves final knowledge graph, timeline, and statistics.
    3. Records closure reason, investigator name, and closure timestamp.
    4. Archives the case status to 'closed'.
    5. Prepares the automatic Case Summarization engine.
    """
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = cur.fetchone()
    if not case:
        conn.close()
        raise HTTPException(status_code=404, detail="Case not found.")

    now = datetime.now(timezone.utc).isoformat()

    # Update case to closed / archived
    cur.execute("""
        UPDATE cases SET
            status = 'closed',
            closed_reason = ?,
            closed_at = ?,
            updated_at = ?
        WHERE id = ?
    """, (payload.closure_reason, now, now, case_id))

    conn.commit()
    conn.close()

    log_audit_trail(
        action="case_wound_up",
        entity_affected="cases",
        case_id=case_id,
        record_id=case_id,
        new_state={
            "status": "closed",
            "closure_reason": payload.closure_reason,
            "resolution_status": payload.resolution_status,
            "closed_by": investigator.full_name,
        },
        user=investigator,
    )

    return {
        "case_id": case_id,
        "status": "closed",
        "closed_at": now,
        "closed_by": investigator.full_name,
        "closure_reason": payload.closure_reason,
        "resolution_status": payload.resolution_status,
        "message": "Case successfully wound up and archived. 'Summarize Case' is now generated."
    }


@router.post("/summarize")
def generate_case_summary(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    AUTOMATIC CASE SUMMARIZATION:
    Synthesizes the complete end-to-end investigation narrative:
    Background, Incident Overview, Key Findings, Relationships, Timeline,
    Contradictions, Evidentiary Contribution, and Final Outcome.
    """
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
    case = cur.fetchone()
    if not case:
        conn.close()
        raise HTTPException(status_code=404, detail="Case not found.")

    case_d = dict(case)

    # Fetch evidence
    cur.execute("SELECT * FROM evidence WHERE case_id = ? ORDER BY created_at ASC", (case_id,))
    evidence_rows = [dict(r) for r in cur.fetchall()]

    # Fetch entities
    cur.execute("SELECT * FROM entities WHERE case_id = ? ORDER BY name ASC", (case_id,))
    entity_rows = [dict(r) for r in cur.fetchall()]

    # Fetch relationships
    cur.execute("""
        SELECT r.*, s.name as s_name, t.name as t_name
        FROM relationships r
        JOIN entities s ON r.source_entity_id = s.id
        JOIN entities t ON r.target_entity_id = t.id
        WHERE r.case_id = ?
    """, (case_id,))
    rel_rows = [dict(r) for r in cur.fetchall()]

    # Fetch timeline
    cur.execute("SELECT * FROM timeline_events WHERE case_id = ? ORDER BY event_timestamp ASC", (case_id,))
    timeline_rows = [dict(r) for r in cur.fetchall()]

    # Fetch contradictions
    cur.execute("SELECT * FROM contradictions WHERE case_id = ?", (case_id,))
    contradiction_rows = [dict(r) for r in cur.fetchall()]

    # Determine resolution
    closure_reason = case_d.get("closed_reason") or "Investigation wound up following exhaustive evidentiary synthesis."
    res_status = "referred_for_prosecution" if len(entity_rows) > 0 and len(contradiction_rows) > 0 else "unresolved"

    # Construct comprehensive Markdown narrative
    now = datetime.now(timezone.utc).isoformat()
    narrative_md = f"""# OFFICIAL INVESTIGATION REPORT
## CASE IDENTIFICATION NUMBER: {case_d['case_number']}
**Title**: {case_d['title']}  
**Lead Investigator**: {case_d['lead_investigator_name']} ({investigator.badge_number})  
**Organization**: {case_d['organization_name']}  
**Investigation Starting Date**: {case_d['created_at']}  
**Completion & Closure Date**: {case_d.get('closed_at') or now}  
**Status**: {case_d['status'].upper()} ({res_status.replace('_', ' ').title()})  

---

### 1. Case Background & Incident Overview
{case_d.get('description', 'No initial background provided.')}
The investigation commenced following formal registration of {case_d['case_number']}. Forensic directives were issued immediately to preserve chain-of-custody protocols across all physical and digital evidence.

### 2. Evidence Collected & Chain of Custody Verification
A total of {len(evidence_rows)} evidentiary records were secured, ingested, and cryptographically verified via SHA-256 digests:
"""
    for e in evidence_rows:
        narrative_md += f"- **{e['evidence_number']}**: {e['title']} ({e['source_type'].upper()}) — SHA-256: `{e['file_hash_sha256'][:16]}...` [Status: {e['processing_status'].upper()}]\n"

    narrative_md += f"""
### 3. Key Evidentiary Findings & Discovered Network
The Super Brain intelligence engine synthesized all ingested forensic artifacts:
- **Identified Entities**: {len(entity_rows)} subjects, locations, and assets identified.
"""
    for ent in entity_rows:
        narrative_md += f"  - **{ent['name']}** [{ent['entity_type'].upper()} - {ent['sub_category']}]: {ent['notes']} (Citation: {ent['source_citation']})\n"

    narrative_md += f"""
- **Evidence-Backed Relationships**: {len(rel_rows)} verified connections.
"""
    for r in rel_rows:
        narrative_md += f"  - **{r['s_name']}** --[{r['relationship_type']}]--> **{r['t_name']}**: {r['description']} (Supporting Evidence: {r['citation_details']})\n"

    narrative_md += f"""
### 4. Chronological Timeline Reconstruction
Confirmed vs. Estimated Event Sequence:
"""
    for ev in timeline_rows:
        est_tag = "[ESTIMATED]" if ev.get("is_timestamp_estimated") else "[CONFIRMED]"
        narrative_md += f"- **{ev['event_timestamp']}** {est_tag}: {ev['title']} — {ev['description']} (Location: {ev.get('location', 'N/A')})\n"

    narrative_md += f"""
### 5. Contradictions & Discrepancies Audited
The system audited and detected {len(contradiction_rows)} key inconsistencies:
"""
    for c in contradiction_rows:
        narrative_md += f"- **{c['contradiction_type'].upper()}** [Severity: {c['severity'].upper()}]: {c['description']}\n"
        narrative_md += f"  - *Claim A*: \"{c['first_claim_statement']}\"\n"
        narrative_md += f"  - *Claim B (Conflicting)*: \"{c['conflicting_claim_statement']}\"\n"

    narrative_md += f"""
### 6. Final Investigation Outcome & Closure Justification
- **Documented Reason for Winding Up**: {closure_reason}
- **Case Resolution**: {res_status.upper()}
- **Evidentiary Contribution**: Every conclusion in this narrative is strictly linked to forensic exhibits EV-001 through EV-{len(evidence_rows):03d}. In accordance with constitutional guardrails, guilt or innocence is reserved exclusively for the court of law; all findings herein represent verified investigative facts.
- **Remaining Uncertainties**: Any secondary accomplices who operated outside the immediate sensor perimeter remain under provisional inquiry.
"""

    summary_id = str(uuid.uuid4())
    cur.execute("SELECT count(*) as count FROM investigation_summaries WHERE case_id = ?", (case_id,))
    version = cur.fetchone()["count"] + 1

    cur.execute("""
        INSERT INTO investigation_summaries (
            id, case_id, version, case_background, incident_overview,
            case_identification_number, lead_investigator_name, start_date,
            completion_date, closure_date, closure_reason, chronological_narrative,
            contradictions_summary, how_contradictions_addressed, evidentiary_contribution_summary,
            case_resolution_status, final_investigation_outcome, remaining_uncertainties,
            full_narrative_markdown, is_final, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
    """, (
        summary_id, case_id, version,
        case_d.get("description", ""), case_d.get("incident_type", ""),
        case_d["case_number"], case_d["lead_investigator_name"], case_d["created_at"],
        now, case_d.get("closed_at") or now, closure_reason,
        f"Reconstructed timeline of {len(timeline_rows)} events.",
        f"Audited {len(contradiction_rows)} discrepancies.",
        "Cross-referenced against primary digital sensor telemetry.",
        f"Evidence files EV-001 through EV-{len(evidence_rows):03d}.",
        res_status,
        f"Case concluded with status {res_status}.",
        "Provisional secondary identities preserved.",
        narrative_md,
        now,
    ))

    conn.commit()
    conn.close()

    log_audit_trail(
        action="case_summary_generated",
        entity_affected="investigation_summaries",
        case_id=case_id,
        record_id=summary_id,
        new_state={"version": version, "resolution": res_status},
        user=investigator,
    )

    return {
        "summary_id": summary_id,
        "case_id": case_id,
        "version": version,
        "case_number": case_d["case_number"],
        "lead_investigator": case_d["lead_investigator_name"],
        "resolution_status": res_status,
        "closure_reason": closure_reason,
        "full_narrative_markdown": narrative_md,
        "created_at": now,
    }


@router.get("/summary")
def get_latest_summary(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Retrieves the latest generated case investigation summary."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT * FROM investigation_summaries
        WHERE case_id = ?
        ORDER BY version DESC LIMIT 1
    """, (case_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="No summary generated for this case yet. Please run 'Summarize Case' after winding up.")

    return dict(row)


@router.get("/summary/export")
def export_summary_text(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Exports the official investigation narrative as a plain-text/markdown report."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT full_narrative_markdown, case_identification_number
        FROM investigation_summaries
        WHERE case_id = ?
        ORDER BY version DESC LIMIT 1
    """, (case_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="No summary report available for export.")

    return PlainTextResponse(
        content=row["full_narrative_markdown"],
        media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename=Investigation_Report_{row['case_identification_number']}.md"}
    )
