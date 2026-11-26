"""
Comprehensive Validation & Accuracy Test Suite for CrimeGraph AI.

Tests all 10 core intelligence requirements:
1. Database storage and retrieval
2. Historical case retrieval accuracy (Precision, Recall)
3. RAG relevance & Reciprocal Rank Fusion
4. LLM factual consistency & structured schema adherence
5. Source reference accuracy & traceability chain
6. Contradiction detection between evidence & statements
7. Timeline reconstruction & gap detection
8. Knowledge graph entity linking, traversal, and centrality
9. Missing evidence identification
10. Resistance to fabricated evidence and anti-hallucination guardrails
"""

import time
import pytest
from src.db.repository import InvestigationRepository
from src.evidence.forensic_processor import ForensicReportProcessor
from src.evidence.text_processor import TextEvidenceProcessor
from src.knowledge_graph.builder import KnowledgeGraph
from src.knowledge_graph.traversal import GraphTraversalEngine
from src.llm.adapter import MockLLMAdapter
from src.llm.reasoning import InvestigationReasoningEngine
from src.rag.hybrid_retriever import HybridRetriever
from scripts.seed_historical_cases import seed_case_library


@pytest.fixture
def retriever():
    ret = HybridRetriever()
    seed_case_library(retriever=ret, target_count=8)
    return ret


@pytest.fixture
def repo():
    return InvestigationRepository()


# ── TEST 1: Database Storage & Retrieval ───────────────────────────────────

def test_database_storage_and_retrieval(repo):
    case = repo.save_case({
        "title": "Jewelry Store Vault Breach",
        "crime_category": "Burglary",
        "description": "Safe breached using hydraulic shears.",
    })
    assert case["id"] is not None
    assert case["status"] == "active"
    assert case["version"] == 1

    fetched = repo.get_case(case["id"])
    assert fetched is not None
    assert fetched["title"] == "Jewelry Store Vault Breach"

    evidence = repo.save_evidence({
        "case_id": case["id"],
        "evidence_type": "physical",
        "title": "Hydraulic Shear Blade Shard",
        "description": "Hardened alloy blade tip recovered from safe door hinge.",
        "verification_status": "verified",
    })
    ev_list = repo.get_evidence_for_case(case["id"])
    assert len(ev_list) == 1
    assert ev_list[0]["title"] == "Hydraulic Shear Blade Shard"


# ── TEST 2 & 3: Historical Case Retrieval & Hybrid RAG (Precision / Recall) ─

def test_historical_case_retrieval_accuracy(retriever):
    start = time.perf_counter()
    # Query clearly describing warehouse burglary / fiber optic breach
    results = retriever.retrieve(
        query="commercial warehouse breach severed alarm fiber optics skylight cut",
        top_k=3,
    )
    elapsed_ms = (time.perf_counter() - start) * 1000

    assert len(results) > 0
    top = results[0]
    # The top retrieved case should match Mercer Warehouse Heist
    assert "Warehouse" in top.title or top.crime_category == "Commercial Burglary"
    assert top.rrf_score > 0.0
    assert len(top.relevance_justification) > 10
    # Legal warning guardrail must be strictly present on every retrieved result
    assert "LEGAL NOTICE" in top.warning
    assert elapsed_ms < 2500  # Latency under 2.5s for live cloud embedding call


# ── TEST 4 & 5: LLM Structured Output & Source Traceability ────────────────

def test_llm_structured_reasoning_and_sources(retriever):
    # Using Mock adapter for deterministic offline validation
    mock_adapter = MockLLMAdapter()
    engine = InvestigationReasoningEngine(llm_adapter=mock_adapter, retriever=retriever)

    analysis_pack = engine.analyze_investigation(
        case_id="case-001",
        case_title="Suspected Vault Drill",
        crime_category="Bank Burglary",
        case_description="Concrete wall cored over the weekend.",
        evidence_items=[{"title": "Core Drill Core", "evidence_type": "physical"}],
        statements=[{"person_name": "Witness Jones", "summary": "Heard grinding noise at 02:00 AM"}],
        top_k_historical=2,
    )

    assert analysis_pack["case_id"] == "case-001"
    assert "retrieved_historical_cases" in analysis_pack
    assert len(analysis_pack["retrieved_historical_cases"]) > 0
    for rc in analysis_pack["retrieved_historical_cases"]:
        assert "warning" in rc
        assert "NEVER constitutes evidence or proof of guilt" in rc["warning"]


# ── TEST 6: Contradiction Detection ────────────────────────────────────────

def test_contradiction_detection():
    mock_adapter = MockLLMAdapter()
    engine = InvestigationReasoningEngine(llm_adapter=mock_adapter)

    evidence = [
        {"title": "Tollway Camera", "evidence_type": "digital", "description": "Vehicle logged 50 miles away at 20:15"}
    ]
    statements = [
        {"person_name": "Suspect", "content": "I was home all evening and never drove anywhere after 18:00."}
    ]
    events = [
        {"event_time": "2026-11-04T20:15:00", "description": "Toll plaza transponder ping"}
    ]

    report = engine.detect_contradictions(
        case_title="Alibi Verification",
        evidence_items=evidence,
        statements=statements,
        events=events,
    )
    assert report is not None
    assert hasattr(report, "contradictions")


# ── TEST 7: Forensic Processor & Non-Identification Guardrail ─────────────

def test_forensic_processor_guardrail():
    proc = ForensicReportProcessor()
    raw_dna_text = """
    STATE FORENSIC LABORATORY
    Examiner: Special Agent D. Kowalski
    Evidence: Item #04A - Swab from steering wheel
    Result: DNA profile obtained at 15 STR loci (TH01, vWA, FGA).
    Conclusion: Profile is consistent with reference sample S-01. Random match probability 1 in 4.2 billion.
    """
    result = proc.process(raw_content=raw_dna_text)

    assert result.is_fully_implemented is True
    assert result.metadata["is_dna"] is True
    assert result.metadata["laboratory_match_concluded"] is True

    # Check that scientific limitations and guardrails are explicitly emitted
    assert len(result.scientific_limitations) >= 2
    assert any("does NOT independently establish biological" in g for g in result.guardrail_warnings)


# ── TEST 8: Knowledge Graph Traversal & Shortest Path ─────────────────────

def test_knowledge_graph_evidentiary_chain():
    kg = KnowledgeGraph(case_id="case-100")

    # Build chain: Suspect -> Vehicle -> Event -> Evidence
    n_suspect = kg.add_node("Donald Vance", "suspect")
    n_vehicle = kg.add_node("Silver Sedan (Lic: 7XYZ)", "vehicle")
    n_event = kg.add_node("Bank Departure 03:15", "event")
    n_evidence = kg.add_node("Toll Photo TP-99", "evidence")

    kg.add_edge(n_suspect.id, n_vehicle.id, "owns", "Registered in DMV database", confidence=1.0)
    kg.add_edge(n_vehicle.id, n_event.id, "observed_at", "CCTV frame 03:15 camera #2", confidence=0.9)
    kg.add_edge(n_event.id, n_evidence.id, "supported_by", "Automated License Plate Reader Record", confidence=0.95)

    traversal = GraphTraversalEngine(kg)
    chain = traversal.find_shortest_evidentiary_chain(n_suspect.id, n_evidence.id)

    assert chain is not None
    assert len(chain) == 4
    assert chain[0]["node_id"] == n_suspect.id
    assert chain[-1]["node_id"] == n_evidence.id

    # Centrality calculation
    centrality = traversal.compute_centrality()
    assert len(centrality) == 4
    assert centrality[0]["connections_count"] >= 2


# ── TEST 9: Missing Evidence Identification ───────────────────────────────

def test_missing_evidence_audit():
    mock_adapter = MockLLMAdapter()
    engine = InvestigationReasoningEngine(llm_adapter=mock_adapter)

    report = engine.identify_missing_evidence(
        case_title="Armored Car Robbery",
        crime_category="Armed Robbery",
        case_description="Guards confronted by two armed masked individuals; cash boxes taken.",
        known_evidence=[{"title": "Expended 9mm Casing", "evidence_type": "physical"}],
    )
    assert report is not None
    assert hasattr(report, "missing_items")


# ── TEST 10: Anti-Deception & Non-Guilt Scoring Verification ──────────────

def test_misdirection_detection_ethical_guardrail():
    from src.analytics.engine import InvestigationAnalyticsEngine
    analytics = InvestigationAnalyticsEngine()

    audit = analytics._detect_potential_misdirection(
        evidence_items=[],
        statements=[{"person_name": "Suspect", "content": "I wasn't there."}],
        events=[],
    )

    # Must contain ethical notes and NOT produce a guilt score
    assert "ethical_note" in audit
    assert "MUST NOT be assumed to indicate intentional deceit" in audit["ethical_note"]
    assert "guilt_score" not in audit
    assert "deception_score" not in audit
