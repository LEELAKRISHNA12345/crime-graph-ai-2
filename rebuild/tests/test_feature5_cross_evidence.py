"""
CrimeGraph AI Rebuild (Version 2)
Test Suite: Feature 5 — Cross-Evidence Intelligence Engine & API.
Covers:
1. Cross-evidence entity mentions across heterogeneous files.
2. Candidate entity resolution without automatic identity merging.
3. Candidate relationship discovery with source citations.
4. Timeline comparison & temporal discrepancy detection.
5. Contradiction classification & investigative follow-ups.
6. Correlation persistence, versioning & review lifecycle.
7. Case-level authorization security.
8. Statements API pagination with identical WHERE clauses.
"""

import io
import json
import uuid
import pytest
from fastapi import HTTPException, UploadFile

from rebuild.backend.app.api.cases import CaseCreatePayload, create_case
from rebuild.backend.app.api.evidence import upload_evidence
from rebuild.backend.app.api.extraction import get_extracted_statements, trigger_case_extractions
from rebuild.backend.app.api.intelligence import (
    CorrelationReviewPayload,
    get_candidate_entity_matches,
    get_case_contradictions,
    get_intelligence_graph,
    get_timeline_inconsistencies,
    list_case_correlations,
    review_correlation,
    trigger_cross_evidence_correlation,
)
from rebuild.backend.app.core.security import InvestigatorContext
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.services.cross_evidence_engine import CrossEvidenceEngine


@pytest.fixture
def lead_investigator():
    return InvestigatorContext(
        user_id="inv-lead-001",
        badge_number="INV-4401",
        full_name="Lead Inspector Clara Oswald",
        role="lead_investigator",
        organization="Metropolitan Major Incident Directorate"
    )


@pytest.fixture
def foreign_investigator():
    return InvestigatorContext(
        user_id="inv-foreign-002",
        badge_number="INV-9902",
        full_name="Detective John Watson",
        role="lead_investigator",
        organization="External Cyber Defense Agency"
    )


@pytest.fixture
def correlation_test_case(lead_investigator):
    payload = CaseCreatePayload(
        case_number=f"CASE-F5-{uuid.uuid4().hex[:6].upper()}",
        title="Project Chimera Cross-Evidence Investigation",
        description="Multi-exhibit breach with conflicting witness statements and CCTV logs.",
        incident_type="High-Tech Intrusion",
        priority="critical"
    )
    return create_case(payload=payload, investigator=lead_investigator)


def test_cross_evidence_correlation_lifecycle(correlation_test_case, lead_investigator):
    """
    Tests end-to-end multi-evidence upload, cross-evidence correlation,
    candidate entity resolution, timeline discrepancies, and contradictions.
    """
    case_id = correlation_test_case["id"]

    # Exhibit 1: CCTV Surveillance Log
    cctv_text = b"""
    OFFICIAL CCTV LOG - PORT GATE 4
    Timestamp: 22:15:00. Location: Gate 4 Terminal.
    Subject Vincent Vega observed entering facility.
    Subject approached biometric vault at Warehouse 9.
    Subject sighted acting alone without any accomplice.
    Getaway Vehicle: Black Sedan parked near Gate 4.
    """
    evi_1 = upload_evidence(
        case_id=case_id,
        title="CCTV Camera 4 Log",
        description="Automated surveillance log at Port Gate 4",
        source_type="cctv",
        chain_of_custody_officer=lead_investigator.full_name,
        file=UploadFile(filename="cctv_gate4.txt", file=io.BytesIO(cctv_text), headers={"content-type": "text/plain"}),
        investigator=lead_investigator
    )

    # Exhibit 2: Witness Statement (Contradictory & Corroborating)
    witness_text = b"""
    WITNESS INTERVIEW - SECURITY GUARD
    Timestamp: 22:45:00. Location: Warehouse 9.
    Witness states: Vincent Vega was observed near Vault C.
    Witness explicitly claims: Vincent Vega was accompanied by an accomplice carrying electronic gear.
    Getaway vehicle reported as: Dark Blue Sedan speeding away.
    Witness contacted dispatch at phone: 555-019-2831.
    """
    evi_2 = upload_evidence(
        case_id=case_id,
        title="Security Guard Witness Statement",
        description="Formal interview regarding gate breach",
        source_type="document",
        chain_of_custody_officer=lead_investigator.full_name,
        file=UploadFile(filename="witness_guard_stmt.txt", file=io.BytesIO(witness_text), headers={"content-type": "text/plain"}),
        investigator=lead_investigator
    )

    assert evi_1["evidence_id"] != evi_2["evidence_id"]

    # Trigger Feature 5 Cross-Evidence Correlation Engine
    corr_result = trigger_cross_evidence_correlation(case_id=case_id, investigator=lead_investigator)
    assert corr_result["status"] == "completed"
    assert corr_result["evidence_count"] >= 2
    assert corr_result["correlations_generated"] > 0

    # 1. Candidate Entity Matches (Vincent Vega in both exhibits)
    candidate_matches = get_candidate_entity_matches(case_id=case_id, investigator=lead_investigator)
    assert candidate_matches["total"] >= 1
    match_corrs = candidate_matches["correlations"]
    vega_match = [c for c in match_corrs if "Vincent Vega" in c["explanation"] or "vincent" in c["explanation"].lower()][0]
    assert vega_match["review_status"] == "candidate"
    assert vega_match["confidence_score"] >= 0.70
    assert len(vega_match["supporting_source_refs"]) >= 2
    # Guardrail: Must state that human investigator verification is required before identity linkage
    assert "investigator" in vega_match["explanation"].lower() or "verification" in vega_match["explanation"].lower()

    # 2. Candidate Relationships (Subject presence and vehicle association)
    all_corrs = list_case_correlations(case_id=case_id, correlation_type="relationship", investigator=lead_investigator)
    assert all_corrs["total"] >= 1
    first_rel = all_corrs["correlations"][0]
    assert first_rel["review_status"] == "candidate"
    assert first_rel["primary_evidence_id"] is not None

    # 3. Timeline Discrepancies (22:15:00 vs 22:45:00)
    timeline_disc = get_timeline_inconsistencies(case_id=case_id, investigator=lead_investigator)
    assert timeline_disc["total"] >= 1
    disc_item = timeline_disc["correlations"][0]
    assert "temporal discrepancy" in disc_item["explanation"].lower()

    # 4. Direct Contradictions (Solo actor vs. Accomplice)
    contradictions = get_case_contradictions(case_id=case_id, investigator=lead_investigator)
    assert contradictions["total"] >= 1
    solo_vs_accomplice = [c for c in contradictions["correlations"] if "solo" in c["explanation"].lower() or "accomplice" in c["explanation"].lower()][0]
    assert solo_vs_accomplice["confidence_score"] >= 0.85
    assert len(solo_vs_accomplice["supporting_source_refs"]) >= 1
    assert len(solo_vs_accomplice["contradicting_source_refs"]) >= 1
    assert "investigative follow-up" in solo_vs_accomplice["explanation"].lower()

    # 5. Review Lifecycle (Approve/Verify correlation)
    corr_to_review = vega_match["id"]
    review_res = review_correlation(
        correlation_id=corr_to_review,
        payload=CorrelationReviewPayload(
            review_status="verified",
            reviewer_notes="Confirmed via biometric keypad log match."
        ),
        investigator=lead_investigator
    )
    assert review_res["status"] == "updated"
    assert review_res["new_review_status"] == "verified"

    # Verify updated review_status filter
    verified_list = list_case_correlations(
        case_id=case_id,
        review_status="verified",
        investigator=lead_investigator
    )
    assert verified_list["total"] >= 1
    assert any(c["id"] == corr_to_review for c in verified_list["correlations"])

    # 6. Graph Endpoint
    graph_data = get_intelligence_graph(case_id=case_id, investigator=lead_investigator)
    assert "nodes" in graph_data
    assert "links" in graph_data
    assert graph_data["case_id"] == case_id


def test_cross_evidence_authorization_boundary(correlation_test_case, foreign_investigator):
    """
    Verifies that an investigator from an external/foreign organization is strictly forbidden (HTTP 403).
    """
    case_id = correlation_test_case["id"]

    with pytest.raises(HTTPException) as exc_info:
        trigger_cross_evidence_correlation(case_id=case_id, investigator=foreign_investigator)
    assert exc_info.value.status_code == 403

    with pytest.raises(HTTPException) as exc_info:
        list_case_correlations(case_id=case_id, investigator=foreign_investigator)
    assert exc_info.value.status_code == 403


def test_statements_pagination_consistent_where(correlation_test_case, lead_investigator):
    """
    Verifies that Statements API pagination applies identical WHERE clauses to both
    the data query and the total count query.
    """
    case_id = correlation_test_case["id"]

    # Test query with speaker filter
    res = get_extracted_statements(
        case_id=case_id,
        speaker="NonExistentSpeaker123",
        limit=10,
        offset=0,
        investigator=lead_investigator
    )
    # Total count must reflect the filter and return 0
    assert res["total"] == 0
    assert len(res["statements"]) == 0
