"""
CrimeGraph AI Rebuild (Version 2)
End-to-End Synthetic Investigation Test.
Verifies the complete investigative lifecycle:
CREATE CASE -> UPLOAD EVIDENCE -> ANALYZE CASE -> EXPLORE RELATIONSHIPS
-> VIEW TIMELINE -> DETECT CONTRADICTIONS -> WIND UP CASE -> SUMMARIZE CASE.
"""

import io
import json
import os
import tempfile
from pathlib import Path
import pytest
from fastapi import UploadFile

from rebuild.backend.app.api.cases import CaseCreatePayload, create_case, get_case, list_cases
from rebuild.backend.app.api.completion import WindUpCasePayload, generate_case_summary, mark_case_completed, wind_up_case
from rebuild.backend.app.api.evidence import upload_evidence
from rebuild.backend.app.api.super_brain import (
    get_case_contradictions,
    get_case_relationship_graph,
    get_case_statistics,
    get_case_timeline,
    inspect_entity,
    trigger_analyze_case,
)
from rebuild.backend.app.core.security import InvestigatorContext
from rebuild.backend.app.db.database import DatabaseManager, get_db
from rebuild.backend.app.services.super_brain_engine import SuperBrainEngine


@pytest.fixture
def investigator():
    return InvestigatorContext(
        badge_number="INV-8821",
        full_name="Detective Inspector Sarah Chen",
        role="lead_investigator",
        organization="Metropolitan Major Incident Directorate"
    )


def test_complete_investigation_lifecycle(investigator):
    """
    Simulates a full criminal investigation scenario:
    Case: The Obsidian Harbor Vault Breach.
    """
    # 1. CREATE CASE with unique case number
    import uuid
    unique_num = f"CASE-E2E-{uuid.uuid4().hex[:6].upper()}"
    case_payload = CaseCreatePayload(
        case_number=unique_num,
        title="Obsidian Harbor Vault Breach Simulation",
        description="Biometric safe cracked at Marine Terminal 4; encrypted access card exfiltrated.",
        incident_type="High-Tech Burglary",
        priority="critical"
    )
    created_case = create_case(payload=case_payload, investigator=investigator)
    case_id = created_case["id"]
    assert created_case["status"] == "active"
    assert created_case["case_number"] == unique_num

    # 2. UPLOAD MULTIPLE EVIDENCE ARTIFACTS
    # Exhibit 1: CCTV Surveillance log
    cctv_content = b"""
    OFFICIAL SURVEILLANCE REPORT - CCTV CAMERA 4
    Timestamp: 2026-11-12T22:18:30Z. Location: Terminal 4.
    Subject identified: Marcus Kane observed breaching North Gate.
    Subject approached biometric keypad at Vault C.
    Secondary Subject observed: Dr. Aris Thorne communicating via radio.
    Getaway Vehicle: Black Sedan sighted departing at 22:40.
    """
    cctv_file = UploadFile(
        filename="cctv_surveillance_terminal4.txt",
        file=io.BytesIO(cctv_content),
        headers={"content-type": "text/plain"}
    )

    evi_1 = upload_evidence(
        case_id=case_id,
        title="CCTV Camera 4 Surveillance Log",
        description="Physical and visual observation at Terminal 4 North Gate.",
        source_type="cctv",
        chain_of_custody_officer=investigator.full_name,
        file=cctv_file,
        investigator=investigator
    )
    assert evi_1["evidence_number"] == "EV-001"
    assert evi_1["is_duplicate"] is False
    assert len(evi_1["file_hash_sha256"]) == 64

    # Exhibit 2: Conflicting Alibi Witness Statement (to test contradiction engine)
    alibi_content = b"""
    WITNESS INTERVIEW STATEMENT
    Witness: Elena Rostova (East Coast Diner Manager)
    Statement: Marcus Kane was seated inside my restaurant 25 miles away between 22:00 and 22:45 having dinner.
    """
    alibi_file = UploadFile(
        filename="witness_alibi_elena.txt",
        file=io.BytesIO(alibi_content),
        headers={"content-type": "text/plain"}
    )
    evi_2 = upload_evidence(
        case_id=case_id,
        title="Witness Statement of Elena Rostova",
        description="Purported dining alibi statement.",
        source_type="witness_statement",
        chain_of_custody_officer=investigator.full_name,
        file=alibi_file,
        investigator=investigator
    )
    assert evi_2["evidence_number"] == "EV-002"

    # 3. TRIGGER MASTER ANALYZE CASE (Super Brain)
    analysis_res = trigger_analyze_case(case_id=case_id, investigator=investigator)
    assert analysis_res["status"] == "success"
    assert analysis_res["entities_identified"] >= 2
    assert analysis_res["relationships_identified"] >= 1
    assert analysis_res["timeline_events_count"] >= 2
    assert analysis_res["contradictions_detected"] >= 1

    # 4. EXPLORE RELATIONSHIP GRAPH (Cytoscape payload)
    graph = get_case_relationship_graph(case_id=case_id, investigator=investigator)
    assert len(graph["nodes"]) >= 2
    assert len(graph["edges"]) >= 1

    # Check node attributes and strict zero fabrication
    node_names = [n["data"]["label"] for n in graph["nodes"]]
    assert any("Marcus Kane" in name for name in node_names)

    # 5. VIEW CHRONOLOGICAL TIMELINE
    timeline_res = get_case_timeline(case_id=case_id, investigator=investigator)
    events = timeline_res["timeline"]
    assert len(events) >= 2
    has_confirmed = any(not e["is_timestamp_estimated"] for e in events)
    has_estimated = any(e["is_timestamp_estimated"] for e in events)
    assert has_confirmed and has_estimated

    # 6. DETECT CONTRADICTIONS
    contra_res = get_case_contradictions(case_id=case_id, investigator=investigator)
    contradictions = contra_res["contradictions"]
    assert len(contradictions) >= 1
    assert any(c["contradiction_type"] == "alibi_mismatch" for c in contradictions)

    # 7. INSPECT ENTITY (Right Inspector Panel)
    marcus_node = next(n for n in graph["nodes"] if "Marcus Kane" in n["data"]["label"])
    inspect_res = inspect_entity(case_id=case_id, entity_id=marcus_node["data"]["id"], investigator=investigator)
    profile = inspect_res.get("person_profile") or inspect_res.get("entity")
    assert profile["name"] == "Marcus Kane"
    assert "presence_and_cctv" in inspect_res or "connections" in inspect_res

    # 8. VERIFY STATISTICAL DASHBOARD (Genuine DB counts)
    stats = get_case_statistics(case_id=case_id, investigator=investigator)
    assert stats["total_evidence"] == 2
    assert stats["processed_evidence"] == 2
    assert stats["people_identified"] >= 1
    assert stats["contradictions_detected"] >= 1

    # 9. CASE COMPLETION & WIND UP
    comp_res = mark_case_completed(case_id=case_id, investigator=investigator)
    assert comp_res["status"] == "completed"

    wind_res = wind_up_case(
        case_id=case_id,
        payload=WindUpCasePayload(
            closure_reason="All digital and physical forensic evidence synthesized for prosecution.",
            resolution_status="referred_for_prosecution"
        ),
        investigator=investigator
    )
    assert wind_res["status"] == "closed"
    assert wind_res["closure_reason"] is not None

    # 10. AUTOMATIC CASE SUMMARIZATION
    summary_res = generate_case_summary(case_id=case_id, investigator=investigator)
    assert summary_res["version"] == 1
    assert "OFFICIAL INVESTIGATION REPORT" in summary_res["full_narrative_markdown"]
    assert unique_num in summary_res["full_narrative_markdown"]
    assert "Marcus Kane" in summary_res["full_narrative_markdown"]
    assert "Contradictions & Discrepancies Audited" in summary_res["full_narrative_markdown"]
