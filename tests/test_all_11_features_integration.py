"""
Comprehensive Integration Test Suite for all 11 CrimeGraph AI Core Intelligence Features.
"""

import pytest
from src.db.repository import InvestigationRepository
from src.intelligence.super_brain import (
    CrimeGraphAISuperBrain,
    CrimeGraphSuperBrain,
    EvidenceCitation,
    SuperBrainFindingResult,
    get_super_brain,
)
from src.rag.hybrid_retriever import HybridRetriever
from src.rag.historical_case_library import HistoricalCaseLibraryEngine
from src.analytics.timeline import AdvancedTimelineEngine, TimePrecision
from src.analytics.contradictions import ContradictionEngine
from src.analytics.hypotheses import CompetingHypothesesEngine
from src.analytics.person_intelligence import PersonIntelligenceEngine
from src.evidence.digital_cctv_intelligence import DigitalCCTVIntelligenceEngine
from src.analytics.report_generator import UnifiedReportGenerator, ConclusionStatus
from src.knowledge_graph.models import EntityType, RelationType, GraphNode, GraphEdge
from src.schemas.evidence import VerificationStatus


@pytest.fixture
def repo(tmp_path):
    db_file = str(tmp_path / "test_11_features_db.json")
    return InvestigationRepository(db_path=db_file)


# ── Feature 1: CrimeGraph Super Brain ─────────────────────────────────────────

def test_feature_01_super_brain_orchestration(repo):
    """Feature 1: Verify CrimeGraphSuperBrain classifies intent and coordinates findings with citations."""
    c = repo.save_case({
        "case_number": "INV-2026-F1",
        "title": "Commercial Depot Intrusion",
        "crime_category": "Commercial Burglary",
        "description": "Safe penetration via high-speed carbide rotary saw.",
    })
    cid = c["id"]

    repo.save_evidence({
        "case_id": cid,
        "evidence_type": "forensic",
        "title": "AFIS Latent Lift Safe Spindle",
        "description": "Friction ridge print matches Marcus Vance.",
        "verification_status": "verified",
        "sha256_hash": "e" * 64,
        "metadata": {"source_file": "AFIS_Docket.pdf", "page_number": 3},
    })

    sb = CrimeGraphSuperBrain(repo=repo)
    assert sb.classify_query_intent("What is the timeline of the suspect?") == "TIMELINE_AND_KINEMATIC_RECONSTRUCTION"
    assert sb.classify_query_intent("Are there any contradictions in statements?") == "CONTRADICTION_AND_CREDIBILITY_AUDIT"
    assert sb.classify_query_intent("Show me historical legal precedents under Section 378 IPC") == "HISTORICAL_PRECEDENT_RESEARCH"

    result = sb.query_super_brain(query="Synthesize alibi against cell telemetry", case_id=cid)
    assert isinstance(result, SuperBrainFindingResult)
    assert result.confidence_score >= 0.70
    assert len(result.evidence_citations) >= 1
    assert len(result.timeline_findings) >= 1
    assert len(result.contradictions) >= 1
    assert len(result.investigative_actions) >= 1
    assert "presumption of innocence" in result.constitutional_notice.lower()


# ── Feature 2: Historical Hybrid RAG Intelligence ─────────────────────────────

def test_feature_02_historical_hybrid_rag():
    """Feature 2: Dense + BM25 RRF search, multi-case comparison, legal reasoning research."""
    retriever = HybridRetriever()
    retriever.index_case(
        case_id="HC-001",
        case_number="HC-2024-001",
        title="Commercial Depot Infiltration Precedent",
        crime_category="Commercial Burglary",
        description="Skylight roof cutting using tungsten saw and alarm fiber bypass.",
        verified_facts=["Tungsten carbide toolmarks identified on safe wall"],
        unverified_claims=[],
        source_references=[{"document": "Case_001_Docket.pdf", "page": 4}],
    )
    retriever.index_case(
        case_id="HC-002",
        case_number="HC-2024-002",
        title="Bank Safe Thermal Penetration",
        crime_category="Commercial Burglary",
        description="Thermic lance cutting into safe wall with electronic keypad spoofing.",
        verified_facts=["Thermic lance slag recovered"],
        unverified_claims=[],
        source_references=[{"document": "Case_002_Docket.pdf", "page": 8}],
    )

    results = retriever.retrieve("skylight roof cutting tungsten saw", top_k=2)
    assert len(results) >= 1
    assert results[0].case_number == "HC-2024-001"
    assert results[0].rrf_score > 0.0

    # Multi-case comparison
    comp = retriever.compare_historical_cases(["HC-001", "HC-002"])
    assert comp["cases_compared_count"] == 2
    assert len(comp["case_profiles"]) == 2

    # Legal reasoning research
    legal = retriever.research_legal_reasoning("tungsten toolmark precedent", top_k=1)
    assert len(legal) >= 1
    assert "legal_ratio_decidendi" in legal[0]


# ── Feature 3: Evidence Intelligence ──────────────────────────────────────────

def test_feature_03_evidence_intelligence(repo):
    """Feature 3: 8 verification statuses, chain of custody, and forensic hash tracking."""
    # Verify all 8 statuses are supported in schema
    assert VerificationStatus.REPORTED.value == "REPORTED"
    assert VerificationStatus.OBSERVED.value == "OBSERVED"
    assert VerificationStatus.DOCUMENTED.value == "DOCUMENTED"
    assert VerificationStatus.EXPERT_REPORTED.value == "EXPERT_REPORTED"
    assert VerificationStatus.CORROBORATED.value == "CORROBORATED"
    assert VerificationStatus.DISPUTED.value == "DISPUTED"
    assert VerificationStatus.UNVERIFIED.value == "UNVERIFIED"
    assert VerificationStatus.AI_HYPOTHESIS.value == "AI_HYPOTHESIS"

    ev = repo.save_evidence({
        "case_id": "test_case",
        "evidence_type": "physical",
        "title": "Tungsten Saw Blade Tooth #EV-1",
        "description": "Carbide tooth fragment recovered from roof.",
        "verification_status": VerificationStatus.CORROBORATED.value,
        "sha256_hash": "a" * 64,
        "chain_of_custody": [{"handler": "Forensic Tech Jones", "action": "Bagged exhibit", "timestamp": "2026-11-04T02:30:00Z"}],
    })
    assert ev["verification_status"] == VerificationStatus.CORROBORATED.value
    assert len(ev["chain_of_custody"]) == 1


# ── Feature 4: Knowledge Graph Intelligence ───────────────────────────────────

def test_feature_04_knowledge_graph_relationships():
    """Feature 4: Standard relation types, source attribution, non-guilt safeguard."""
    # Ensure all required relation types are present
    assert RelationType.PERSON_INVOLVED_IN_CASE.value == "PERSON_INVOLVED_IN_CASE"
    assert RelationType.PERSON_CONNECTED_TO_EVIDENCE.value == "PERSON_CONNECTED_TO_EVIDENCE"
    assert RelationType.PERSON_PRESENT_AT_LOCATION.value == "PERSON_PRESENT_AT_LOCATION"
    assert RelationType.WITNESS_REPORTED_EVENT.value == "WITNESS_REPORTED_EVENT"
    assert RelationType.EVIDENCE_SUPPORTS_HYPOTHESIS.value == "EVIDENCE_SUPPORTS_HYPOTHESIS"
    assert RelationType.EVIDENCE_CONTRADICTS_HYPOTHESIS.value == "EVIDENCE_CONTRADICTS_HYPOTHESIS"
    assert RelationType.EVENT_OCCURRED_AT_LOCATION.value == "EVENT_OCCURRED_AT_LOCATION"
    assert RelationType.CASE_SIMILAR_TO_CASE.value == "CASE_SIMILAR_TO_CASE"

    edge = GraphEdge(
        source_id="PERSON_1",
        target_id="EVIDENCE_1",
        relation_type=RelationType.PERSON_CONNECTED_TO_EVIDENCE,
        source_description="AFIS Latent Print Match Report",
        source_document="AFIS_Lab_Report_FP401.pdf",
        source_location="Page 3",
        verification_status="verified",
    )
    assert edge.source_document == "AFIS_Lab_Report_FP401.pdf"
    assert "never imply criminal guilt" in edge.constitutional_notice.lower()


# ── Feature 5: Timeline Reconstruction ────────────────────────────────────────

def test_feature_05_timeline_reconstruction():
    """Feature 5: Precision tagging, velocity physics, never converting uncertain to exact."""
    engine = AdvancedTimelineEngine(max_realistic_ground_speed_mph=90.0)

    events = [
        {
            "id": "EV-1",
            "description": "Roof incision detected",
            "event_time": "2026-11-04T01:15:00Z",
            "time_precision": TimePrecision.EXACT.value,
            "verification_status": "verified",
            "latitude": 40.7128,
            "longitude": -74.0060,
        },
        {
            "id": "EV-2",
            "description": "Suspect claimed diner presence in Queens",
            "event_time": "2026-11-04T01:25:00Z",  # 10 minutes later
            "time_precision": TimePrecision.APPROXIMATE.value,
            "verification_status": "unverified",
            "latitude": 40.7282,
            "longitude": -73.7949,  # ~11 miles away -> requires 66+ mph
        },
    ]

    res = engine.reconstruct_timeline(events)
    assert len(res["chronological_events"]) == 2
    assert len(res["confirmed_timepoints"]) >= 1
    assert len(res["estimated_timepoints"]) >= 1
    assert "uncertain and estimated times are strictly preserved" in res["constitutional_safeguard"].lower()


# ── Feature 6: Contradiction Detection ────────────────────────────────────────

def test_feature_06_contradiction_detection():
    """Feature 6: Pairwise conflict, materiality, innocent explanations."""
    engine = ContradictionEngine()

    statements = [
        {
            "id": "ST-01",
            "person_id": "Marcus Vance",
            "content": "I was dining at the Queens diner all night between 01:00 and 03:00.",
            "original_file_path": "Deposition_Vance.pdf",
            "statement_date": "2026-11-05T10:00:00Z",
        }
    ]
    evidence = [
        {
            "id": "EV-CDR",
            "evidence_type": "digital",
            "title": "Subpoena Carrier Cell Tower CDR",
            "description": "Device registered cell tower sector ping within 480m of warehouse at 01:42 EST.",
            "verification_status": "verified",
            "metadata": {"source_file": "Carrier_Dump.csv", "page_number": 14},
        }
    ]

    contras = engine.analyze_contradictions(statements=statements, evidence_items=evidence)
    assert len(contras) >= 1
    c = contras[0]
    assert c.is_material is True
    assert len(c.innocent_explanations) >= 2
    assert "diner" in c.additional_info_needed.lower()


# ── Feature 7: Multiple Hypothesis Intelligence (ACH) ─────────────────────────

def test_feature_07_multiple_hypotheses_ach():
    """Feature 7: ACH matrix, challenging primary theory, discriminating inquiries."""
    engine = CompetingHypothesesEngine()
    ach = engine.generate_case_ach_matrix(
        case_title="Commercial Depot Vault Breach",
        crime_category="Commercial Burglary",
        evidence_items=[{"id": "EV-1", "description": "Tungsten carbide saw tooth kerf on safe"}],
    )
    assert len(ach.hypotheses_evaluated) >= 2
    assert ach.most_credible_hypothesis is not None
    assert len(ach.discriminating_inquiries) >= 1
    assert "SAFEGUARD" in ach.safeguard_notice


# ── Feature 8: Suspect & Witness Intelligence ─────────────────────────────────

def test_feature_08_suspect_and_witness_intelligence():
    """Feature 8: Witness firsthand vs hearsay, suspect presence vs opportunity vs participation."""
    engine = PersonIntelligenceEngine()

    witness = engine.build_witness_profile(
        person={"id": "W1", "name": "Arthur Henderson"},
        case_id="CASE_TEST",
        statements=[{
            "id": "ST-101",
            "content": "I saw a dark van near loading bay at 00:50. Someone said it had out of state plates.",
            "original_file_path": "Statement_Henderson.pdf",
        }],
    )
    assert len(witness.firsthand_observations) >= 1
    assert len(witness.hearsay_claims) >= 1  # "Someone said..."

    suspect = engine.build_suspect_profile(
        person={"id": "S1", "name": "Marcus Vance"},
        case_id="CASE_TEST",
        evidence_items=[
            {
                "id": "EV-1",
                "evidence_type": "forensic",
                "title": "AFIS Latent Lift Marcus Vance",
                "description": "Friction ridge print on safe spindle matching Marcus Vance.",
            },
            {
                "id": "EV-2",
                "evidence_type": "digital",
                "title": "Cell Tower Telemetry",
                "description": "Cell tower proximity within 480m of warehouse for Marcus Vance device.",
            },
        ],
    )
    assert len(suspect.evidential_breakdown.participation_evidence) >= 1
    assert len(suspect.evidential_breakdown.presence_evidence) >= 1
    assert len(suspect.evidential_breakdown.innocent_explanations) >= 2


# ── Feature 9: Digital and CCTV Intelligence ──────────────────────────────────

def test_feature_09_digital_and_cctv_intelligence():
    """Feature 9: Frame references, FOV limitations, device vs human operator separation."""
    engine = DigitalCCTVIntelligenceEngine()

    obs = engine.evaluate_cctv_exhibit(
        exhibit_id="CCTV-04",
        camera_id="CAM-04",
        location="North Vault Corridor",
        frame_timestamp="2026-11-04T01:45:10Z",
        frame_number=14205,
        observed_actions="Silhouette in dark jumpsuit carrying rotary tool entering frame.",
    )
    assert obs.frame_number == 14205
    assert "cannot definitively identify a specific human individual" in obs.facial_identification_disclaimer.lower()

    audit = engine.audit_digital_provenance(
        exhibit_id="CDR-12",
        generating_system="Verizon Wireless CDR Mediation Switch",
        account="Subpoena MSISDN #917-555-0192",
        hardware_id="IMEI 354891092837102",
        operator_lead="Marcus Vance",
    )
    assert audit.generating_system == "Verizon Wireless CDR Mediation Switch"
    assert audit.courtroom_admissibility_status == "PENDING_JUDICIAL_AUTHENTICATION"


# ── Feature 10: Automatic Document Ingestion ──────────────────────────────────

def test_feature_10_automatic_document_ingestion():
    """Feature 10: HistoricalCaseLibraryEngine batch methods contract."""
    engine = HistoricalCaseLibraryEngine()
    assert hasattr(engine, "start_background_batch_job")
    assert hasattr(engine, "get_batch_job_status")
    assert hasattr(engine, "get_batch_job_results")
    assert hasattr(engine, "process_case_file")
    assert hasattr(engine, "retry_failed_cases")
    assert hasattr(engine, "cancel_batch_job")


# ── Feature 11: Unified Investigation Report Generator ────────────────────────

def test_feature_11_unified_investigation_report(repo):
    """Feature 11: 15 mandatory sections, standard conclusion statuses, Markdown rendering."""
    c = repo.save_case({
        "case_number": "INV-2026-REPORT",
        "title": "Commercial Depot Intrusion",
        "crime_category": "Commercial Burglary",
    })
    generator = UnifiedReportGenerator()
    report = generator.generate_report(
        case=c,
        evidence_items=[{"id": "EV-1", "evidence_type": "physical", "title": "Saw Tooth", "description": "Tungsten fragment"}],
        statements=[{"id": "ST-1", "author": "Guard", "content": "Saw van at 00:50"}],
        events=[{"event_time": "2026-11-04T01:15:00Z", "description": "Breach"}],
        persons=[{"id": "P1", "name": "Marcus Vance", "person_type": "suspect"}],
    )

    assert report.conclusion_status in (
        ConclusionStatus.SUPPORTED,
        ConclusionStatus.PARTLY_SUPPORTED,
        ConclusionStatus.DISPUTED,
        ConclusionStatus.INSUFFICIENT_SOURCE_INFORMATION,
    )
    d = report.to_dict()
    # Verify all 15 sections are populated
    for sec_num in [f"{i:02d}" for i in range(1, 16)]:
        matching = [k for k in d["sections"].keys() if k.startswith(sec_num)]
        assert len(matching) == 1, f"Missing section {sec_num} in report"

    md = report.to_markdown()
    assert "# UNIFIED INVESTIGATION DOSSIER" in md
    assert "## 1. Investigation Overview" in md
    assert "## 15. Investigator Review Status" in md
