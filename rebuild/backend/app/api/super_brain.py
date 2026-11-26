"""
CrimeGraph AI Rebuild (Version 2)
Module 3 & 4 — Super Brain, Graph, Timeline, Statistics & Person Intelligence API.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status

from rebuild.backend.app.core.security import InvestigatorContext, get_current_investigator, log_audit_trail
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.db.neo4j_client import get_neo4j_client
from rebuild.backend.app.services.super_brain_engine import get_super_brain

logger = logging.getLogger("crimegraph.super_brain_api")
router = APIRouter(prefix="/cases/{case_id}", tags=["Super Brain & Command Center"])


@router.post("/analyze")
def trigger_analyze_case(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """MASTER INVESTIGATION TRIGGER: Runs Super Brain intelligence extraction."""
    brain = get_super_brain()
    try:
        result = brain.analyze_case(case_id=case_id, trigger_type="manual_analyze_case")
        log_audit_trail(
            action="case_analyzed_by_super_brain",
            entity_affected="analysis_history",
            case_id=case_id,
            new_state=result,
            user=investigator,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Super Brain analysis failed: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@router.get("/graph")
def get_case_relationship_graph(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    Exports the case knowledge graph formatted for the Holographic Cytoscape.js canvas:
    Returns nodes and edges backed by the graph engine with entity types, categories, and evidence citations.
    """
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM entities WHERE case_id = ?", (case_id,))
    entity_rows = cur.fetchall()

    cur.execute("SELECT * FROM relationships WHERE case_id = ?", (case_id,))
    rel_rows = cur.fetchall()
    conn.close()

    nodes = []
    edges = []

    for r in entity_rows:
        e = dict(r)
        nodes.append({
            "data": {
                "id": str(e["id"]),
                "label": e["name"],
                "type": e["entity_type"],
                "subCategory": e["sub_category"],
                "confidence": e["confidence_score"],
                "status": e["provisional_status"],
                "citation": e["source_citation"],
                "evidenceId": e["primary_evidence_id"],
                "notes": e["notes"],
            }
        })

    for r in rel_rows:
        rel = dict(r)
        evidence_ids = []
        if rel.get("supporting_evidence_ids"):
            try:
                evidence_ids = json.loads(rel["supporting_evidence_ids"])
            except Exception:
                pass

        edges.append({
            "data": {
                "id": str(rel["id"]),
                "source": str(rel["source_entity_id"]),
                "target": str(rel["target_entity_id"]),
                "label": rel["relationship_type"],
                "description": rel["description"],
                "evidenceIds": evidence_ids,
                "citation": rel["citation_details"],
                "status": rel["verification_status"],
                "confidence": rel["confidence_score"],
            }
        })

    return {"nodes": nodes, "edges": edges}


@router.get("/timeline")
def get_case_timeline(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Retrieves chronological investigation timeline with confirmed vs estimated flags."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM timeline_events WHERE case_id = ? ORDER BY event_timestamp ASC", (case_id,))
    rows = cur.fetchall()
    conn.close()

    events = []
    for r in rows:
        d = dict(r)
        d["is_timestamp_estimated"] = bool(d["is_timestamp_estimated"])
        if d.get("related_entity_ids"):
            try:
                d["related_entity_ids"] = json.loads(d["related_entity_ids"])
            except Exception:
                pass
        events.append(d)

    return {"timeline": events, "total": len(events)}


@router.get("/contradictions")
def get_case_contradictions(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Retrieves all detected contradictions with opposing claims and severity ratings."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM contradictions WHERE case_id = ? ORDER BY created_at DESC", (case_id,))
    rows = cur.fetchall()
    conn.close()

    contradictions = []
    for r in rows:
        d = dict(r)
        if d.get("involved_entity_ids"):
            try:
                d["involved_entity_ids"] = json.loads(d["involved_entity_ids"])
            except Exception:
                pass
        if d.get("involved_evidence_ids"):
            try:
                d["involved_evidence_ids"] = json.loads(d["involved_evidence_ids"])
            except Exception:
                pass
        contradictions.append(d)

    return {"contradictions": contradictions, "total": len(contradictions)}


@router.get("/hypotheses")
def get_case_hypotheses(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Retrieves competing investigative hypotheses with supporting and disconfirming points."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM hypotheses WHERE case_id = ? ORDER BY created_at DESC", (case_id,))
    rows = cur.fetchall()
    conn.close()

    hypotheses = []
    for r in rows:
        d = dict(r)
        for fld in ["supporting_evidence_ids", "disconfirming_evidence_ids", "supporting_points", "disconfirming_points"]:
            if d.get(fld):
                try:
                    d[fld] = json.loads(d[fld])
                except Exception:
                    pass
        hypotheses.append(d)

    return {"hypotheses": hypotheses, "total": len(hypotheses)}


@router.get("/statistics")
def get_case_statistics(
    case_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Computes genuine database-derived metrics for dashboard analytics."""
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    # Evidence metrics
    cur.execute("SELECT count(*) as count FROM evidence WHERE case_id = ?", (case_id,))
    total_evidence = cur.fetchone()["count"]

    cur.execute("SELECT count(*) as count FROM evidence WHERE case_id = ? AND processing_status != 'pending'", (case_id,))
    processed_evidence = cur.fetchone()["count"]

    cur.execute("SELECT count(*) as count FROM evidence WHERE case_id = ? AND source_type IN ('digital_cdr', 'cctv')", (case_id,))
    digital_evidence = cur.fetchone()["count"]

    # Entities metrics
    cur.execute("SELECT count(*) as count FROM entities WHERE case_id = ? AND entity_type = 'person'", (case_id,))
    people_identified = cur.fetchone()["count"]

    cur.execute("SELECT count(*) as count FROM entities WHERE case_id = ? AND entity_type = 'location'", (case_id,))
    locations_identified = cur.fetchone()["count"]

    cur.execute("SELECT count(*) as count FROM entities WHERE case_id = ? AND entity_type = 'vehicle'", (case_id,))
    vehicles_identified = cur.fetchone()["count"]

    # Relationships metrics
    cur.execute("SELECT count(*) as count FROM relationships WHERE case_id = ?", (case_id,))
    total_relationships = cur.fetchone()["count"]

    cur.execute("SELECT count(*) as count FROM relationships WHERE case_id = ? AND verification_status = 'verified'", (case_id,))
    verified_relationships = cur.fetchone()["count"]
    unverified_relationships = total_relationships - verified_relationships

    # Timeline, Contradictions, Hypotheses
    cur.execute("SELECT count(*) as count FROM timeline_events WHERE case_id = ?", (case_id,))
    timeline_events = cur.fetchone()["count"]

    # Contradiction metrics: Distinguish contradiction groups from individual records
    cur.execute("SELECT * FROM contradictions WHERE case_id = ?", (case_id,))
    contra_rows = [dict(r) for r in cur.fetchall()]
    unique_groups = {r["contradiction_type"] for r in contra_rows if r.get("contradiction_type")}
    contradiction_groups_count = len(unique_groups)
    contradiction_records_count = len(contra_rows)
    conflicting_passages_count = sum(
        (1 if r.get("first_claim_statement") else 0) + (1 if r.get("conflicting_claim_statement") else 0)
        for r in contra_rows
    )
    pending_reviews_count = sum(1 for r in contra_rows if r.get("status") in ["detected", "candidate", "pending"])
    resolved_contradictions_count = sum(1 for r in contra_rows if r.get("status") == "resolved")
    contradictions_detected = contradiction_groups_count  # Align high-level metric with unique discrepancy groups

    cur.execute("SELECT count(*) as count FROM hypotheses WHERE case_id = ?", (case_id,))
    hypotheses_count = cur.fetchone()["count"]

    cur.execute("SELECT count(*) as count FROM analysis_history WHERE case_id = ?", (case_id,))
    investigation_updates = cur.fetchone()["count"]

    conn.close()

    return {
        "case_id": case_id,
        "total_evidence": total_evidence,
        "processed_evidence": processed_evidence,
        "digital_evidence_records": digital_evidence,
        "people_identified": people_identified,
        "locations_identified": locations_identified,
        "vehicles_identified": vehicles_identified,
        "total_relationships": total_relationships,
        "verified_relationships": verified_relationships,
        "unverified_relationships": unverified_relationships,
        "timeline_events": timeline_events,
        "contradictions_detected": contradictions_detected,
        "contradiction_groups_count": contradiction_groups_count,
        "contradiction_records_count": contradiction_records_count,
        "conflicting_passages_count": conflicting_passages_count,
        "pending_reviews_count": pending_reviews_count,
        "resolved_contradictions_count": resolved_contradictions_count,
        "hypotheses_generated": hypotheses_count,
        "investigation_updates": investigation_updates,
    }


@router.get("/entities/{entity_id}/intelligence")
def get_person_relationship_intelligence(
    case_id: str,
    entity_id: str,
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """
    DEEP PERSON RELATIONSHIP INTELLIGENCE:
    Returns:
    - Person profile & aliases
    - Connected individuals
    - Recorded telephony / CDR calls
    - Financial relationships
    - CCTV & witness observations
    - Timeline appearances
    - Contradictions & disconfirming points
    - Evidence Accuracy Panel (Source citations, extraction confidence, limitations)
    """
    db = get_db()
    conn = db.get_connection()
    cur = conn.cursor()

    cur.execute("SELECT * FROM entities WHERE id = ? AND case_id = ?", (entity_id, case_id))
    ent = cur.fetchone()
    if not ent:
        conn.close()
        raise HTTPException(status_code=404, detail="Entity not found.")

    entity_data = dict(ent)
    person_name = entity_data["name"]

    # Connected relationships
    cur.execute("""
        SELECT r.*,
               s.name as source_name, s.entity_type as source_type,
               t.name as target_name, t.entity_type as target_type
        FROM relationships r
        JOIN entities s ON r.source_entity_id = s.id
        JOIN entities t ON r.target_entity_id = t.id
        WHERE r.case_id = ? AND (r.source_entity_id = ? OR r.target_entity_id = ?)
    """, (case_id, entity_id, entity_id))
    rel_rows = [dict(r) for r in cur.fetchall()]

    # Categorize relationships
    connected_people = []
    recorded_calls = []
    financial_relations = []
    presence_sightings = []

    for r in rel_rows:
        is_outgoing = r["source_entity_id"] == entity_id
        conn_name = r["target_name"] if is_outgoing else r["source_name"]
        conn_type = r["target_type"] if is_outgoing else r["source_type"]
        rel_type = r["relationship_type"]

        entry = {
            "relationship_id": r["id"],
            "type": rel_type,
            "connected_to": conn_name,
            "entity_type": conn_type,
            "description": r["description"],
            "citation": r["citation_details"],
            "status": r["verification_status"],
            "confidence": r["confidence_score"]
        }

        if rel_type == "COMMUNICATED_WITH":
            recorded_calls.append(entry)
        elif rel_type == "TRANSACTED_WITH":
            financial_relations.append(entry)
        elif rel_type in ["PRESENT_AT", "SIGHTED_WITH"]:
            presence_sightings.append(entry)
        elif conn_type == "person":
            connected_people.append(entry)

    # Timeline appearances
    cur.execute("""
        SELECT * FROM timeline_events
        WHERE case_id = ? AND (description LIKE ? OR related_entity_ids LIKE ?)
        ORDER BY event_timestamp ASC
    """, (case_id, f"%{person_name}%", f"%{entity_id}%"))
    timeline_appearances = [dict(t) for t in cur.fetchall()]

    # Contradictions
    cur.execute("""
        SELECT * FROM contradictions
        WHERE case_id = ? AND (description LIKE ? OR involved_entity_ids LIKE ?)
    """, (case_id, f"%{person_name}%", f"%{entity_id}%"))
    contradictions = [dict(c) for c in cur.fetchall()]

    # Evidence Accuracy Panel records
    cur.execute("""
        SELECT f.*, e.file_name, e.evidence_number, e.source_type
        FROM evidence_findings f
        JOIN evidence e ON f.evidence_id = e.id
        WHERE f.case_id = ? AND f.extracted_value LIKE ?
    """, (case_id, f"%{person_name}%"))
    accuracy_records = [dict(a) for a in cur.fetchall()]

    conn.close()

    return {
        "person_profile": entity_data,
        "connected_individuals": connected_people,
        "recorded_calls": recorded_calls,
        "financial_relationships": financial_relations,
        "presence_and_cctv": presence_sightings,
        "timeline_appearances": timeline_appearances,
        "contradictions": contradictions,
        "evidence_accuracy_panel": {
            "findings_count": len(accuracy_records),
            "citations": accuracy_records,
            "limitations": "Automated network association does NOT establish guilt or legal culpability."
        }
    }


# Backwards compatibility alias for inspector
inspect_entity = get_person_relationship_intelligence

