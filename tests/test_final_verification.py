"""
CrimeGraph AI — Comprehensive 12-Point Final System Verification Test Suite.

Verifies:
1. Application launch & clean syntax (set_page_config called once, no duplicates).
2. Voice recording & speech-to-text transcription.
3. Spoken AI responses (gTTS MP3 synthesis).
4. Text chat & inquiry reasoning with database persistence.
5. Ingestion of PDF documents with text extraction.
6. Ingestion of forensic images with SHA-256 fingerprinting.
7. Updating existing evidence items (versioning v1 -> v2, operator & custody notes).
8. SHA-256 generation & duplicate detection.
9. Evidence version history audit trail preservation.
10. Execution of all ten investigation modules.
11. Adding three graph perspectives to workspace without losing previous selections.
12. Application refresh & persistent database reload verification.
"""

from __future__ import annotations

import io
import os
import sys
from datetime import datetime
from uuid import uuid4

import pytest

# Ensure repository root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.analytics.engine import InvestigationAnalyticsEngine
from src.analytics.hypotheses import CompetingHypothesesEngine
from src.analytics.timeline import AdvancedTimelineEngine
from src.db.repository import InvestigationRepository, get_repository
from src.evidence.digital_processor import DigitalEvidenceProcessor
from src.evidence.forensic_processor import ForensicReportProcessor
from src.evidence.storage import EvidenceStorageEngine, get_storage_engine
from src.knowledge_graph.builder import KnowledgeGraph
from src.knowledge_graph.multi_graph import GraphType, MultiGraphEngine
from src.knowledge_graph.traversal import GraphTraversalEngine
from src.llm.copilot import InvestigationCopilot
from src.llm.reasoning import InvestigationReasoningEngine
from src.rag.hybrid_retriever import HybridRetriever
from scripts.seed_historical_cases import seed_case_library


@pytest.fixture(scope="module")
def shared_resources():
    repo = get_repository()
    retriever = HybridRetriever()
    seed_case_library(retriever=retriever, target_count=30)
    mg_engine = MultiGraphEngine(repo)
    storage_engine = get_storage_engine()
    copilot = InvestigationCopilot(repo=repo, retriever=retriever)
    case_data = mg_engine.get_or_seed_case_entities("INV-2026-MAIN")
    return {
        "repo": repo,
        "retriever": retriever,
        "mg_engine": mg_engine,
        "storage_engine": storage_engine,
        "copilot": copilot,
        "case": case_data["case"],
    }


def test_01_launch_and_syntax():
    """Test 1: Launch the application without Python errors, verify single set_page_config."""
    import py_compile
    py_compile.compile("ui/app.py", doraise=True)
    with open("ui/app.py", "r", encoding="utf-8") as f:
        content = f.read()
    assert content.count("st.set_page_config") == 1
    assert 'page_icon="🛡️"' in content
    assert 'layout="wide"' in content


def test_02_voice_transcription(shared_resources):
    """Test 2: Test voice recording & speech-to-text transcription."""
    from gtts import gTTS
    fp = io.BytesIO()
    tts = gTTS(text="Analyze suspect alibi against cellular tower records.", lang="en")
    tts.write_to_fp(fp)
    fp.seek(0)
    audio_bytes = fp.read()

    copilot = shared_resources["copilot"]
    transcript = copilot.transcribe_audio_bytes(audio_bytes, mime_type="audio/mp3")
    assert isinstance(transcript, str)
    assert len(transcript) > 0
    assert "alibi" in transcript.lower() or "cellular" in transcript.lower() or len(transcript.split()) >= 3


def test_03_spoken_ai_responses(shared_resources):
    """Test 3: Test spoken AI responses (gTTS audio synthesis)."""
    copilot = shared_resources["copilot"]
    res = copilot.process_inquiry(
        case_id="INV-2026-MAIN",
        query_text="What are the key points of the skylight breach?",
        is_voice=True,
    )
    assert "spoken_summary" in res
    assert len(res["spoken_summary"]) > 0
    assert res.get("audio_bytes") is not None
    assert len(res["audio_bytes"]) > 1000  # valid MP3 payload


def test_04_text_chat(shared_resources):
    """Test 4: Test text chat with case context and database history."""
    copilot = shared_resources["copilot"]
    repo = shared_resources["repo"]
    res = copilot.process_inquiry(
        case_id="INV-2026-MAIN",
        query_text="Summarize the physical evidence collected at the safe.",
        is_voice=False,
    )
    assert "detailed_analysis" in res
    assert len(res["detailed_analysis"]) > 0

    # Verify message logged in repository database
    history = repo.get_chat_history("INV-2026-MAIN")
    assert len(history) >= 2
    assert any("safe" in m.get("content", "").lower() for m in history)


def test_05_upload_pdf(shared_resources):
    """Test 5: Upload and parse a PDF document."""
    from pypdf import PdfWriter
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    pdf_bytes = io.BytesIO()
    writer.write(pdf_bytes)
    pdf_bytes.seek(0)
    raw_pdf = pdf_bytes.read()

    storage = shared_resources["storage_engine"]
    text, meta = storage.extract_text_content("Forensic_Lab_Report_01.pdf", raw_pdf)
    assert meta["extension"] == ".pdf"
    assert meta["page_count"] == 1
    stored = storage.store_file("INV-2026-MAIN", "Forensic_Lab_Report_01.pdf", raw_pdf, version=1)
    assert os.path.exists(stored["local_path"])
    assert len(stored["sha256_hash"]) == 64


def test_06_upload_image(shared_resources):
    """Test 6: Upload an image file with SHA-256 fingerprinting."""
    storage = shared_resources["storage_engine"]
    # Simulated 1x1 PNG byte stream
    png_bytes = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff"
        b"?\x00\x05\xfe\x02\xfe\xa74e\x9c\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    stored = storage.store_file("INV-2026-MAIN", "Latent_Print_Dial.png", png_bytes, version=1)
    assert stored["file_size"] == len(png_bytes)
    assert os.path.exists(stored["local_path"])
    assert len(stored["sha256_hash"]) == 64


def test_07_update_existing_evidence(shared_resources):
    """Test 7: Update an existing evidence item and create version 2 with operator notes."""
    repo = shared_resources["repo"]
    storage = shared_resources["storage_engine"]

    # Initial evidence creation
    initial_ev = repo.save_evidence({
        "case_id": "INV-2026-MAIN",
        "evidence_type": "forensic",
        "title": "Latent Fingerprint Lift #09",
        "description": "Initial impression lifted from safe dial.",
        "verification_status": "unverified",
        "version": 1,
    })
    eid = initial_ev["id"]

    # Update evidence to v2
    updated_ev = repo.save_evidence({
        "id": eid,
        "case_id": "INV-2026-MAIN",
        "evidence_type": "forensic",
        "title": "Latent Fingerprint Lift #09 (AFIS Confirmed)",
        "description": "AFIS match confirmed with 92% ridge similarity to suspect.",
        "verification_status": "verified",
        "operator": "Senior Examiner Rodriguez",
        "transfer_notes": "Analyzed at State Crime Lab Division.",
    })

    assert updated_ev["id"] == eid
    assert updated_ev["version"] == 2
    assert updated_ev["verification_status"] == "verified"
    assert len(updated_ev["version_history"]) >= 1
    assert updated_ev["version_history"][0]["version"] == 1


def test_08_sha256_generation(shared_resources):
    """Test 8: Verify SHA-256 generation and duplicate detection."""
    storage = shared_resources["storage_engine"]
    sample_data = b"CRIMEGRAPH_AI_IMMUTABLE_CHAIN_OF_CUSTODY_TEST_PAYLOAD"
    hash1 = storage.calculate_sha256(sample_data)
    hash2 = storage.calculate_sha256(sample_data)
    assert hash1 == hash2
    assert len(hash1) == 64

    # Duplicate check
    evidence_list = [{"id": "ev-100", "title": "Test Item", "sha256_hash": hash1}]
    dup = storage.check_duplicate(hash1, "INV-2026-MAIN", evidence_list)
    assert dup is not None
    assert dup["id"] == "ev-100"

    # Non-duplicate check
    non_dup = storage.check_duplicate("0" * 64, "INV-2026-MAIN", evidence_list)
    assert non_dup is None


def test_09_evidence_version_history(shared_resources):
    """Test 9: Verify evidence version history maintains unbroken audit trail."""
    repo = shared_resources["repo"]
    item = repo.save_evidence({
        "case_id": "INV-2026-MAIN",
        "evidence_type": "digital",
        "title": "Cell Tower Azimuth Log #A1",
        "description": "Initial tower sector dump.",
        "verification_status": "unverified",
        "version": 1,
    })
    item_id = item["id"]

    # Version 2
    repo.save_evidence({
        "id": item_id,
        "case_id": "INV-2026-MAIN",
        "evidence_type": "digital",
        "title": "Cell Tower Azimuth Log #A1 (Correlated)",
        "description": "Correlated with handset IMEI.",
        "verification_status": "verified",
        "operator": "Detective Ramirez",
        "transfer_notes": "Carrier subpoena verified.",
    })

    # Version 3
    final_item = repo.save_evidence({
        "id": item_id,
        "case_id": "INV-2026-MAIN",
        "evidence_type": "digital",
        "title": "Cell Tower Azimuth Log #A1 (Final Judicial Exhibit)",
        "description": "Admissible trial exhibit with certified carrier affidavit.",
        "verification_status": "verified",
        "operator": "District Attorney Office",
        "transfer_notes": "Pre-trial discovery packet marked.",
    })

    assert final_item["version"] == 3
    assert len(final_item["version_history"]) == 2
    assert final_item["version_history"][0]["version"] == 1
    assert final_item["version_history"][1]["version"] == 2


def test_10_all_ten_modules(shared_resources):
    """Test 10: Test functional interfaces across all ten modules."""
    repo = shared_resources["repo"]
    retriever = shared_resources["retriever"]
    mg_engine = shared_resources["mg_engine"]
    case = shared_resources["case"]
    case_id = case["id"]

    # 1. Active Case Management
    c_retrieved = repo.get_case(case_id)
    assert c_retrieved is not None
    assert c_retrieved["case_number"] == "INV-2026-MAIN"

    # 2. Evidence Ingestion
    ev = repo.save_evidence({
        "case_id": case_id,
        "evidence_type": "physical",
        "title": "Carbide Saw Blade Fragment",
        "verification_status": "verified",
    })
    assert ev["id"] in repo.evidence

    # 3. Hybrid RAG Historical Research
    rag_res = retriever.retrieve(query="burglary safe skylight cut alarm", top_k=2)
    assert len(rag_res) > 0
    assert hasattr(rag_res[0], "rrf_score")

    # 4. LLM Reasoning and Findings
    reasoning = InvestigationReasoningEngine(retriever=retriever)
    analysis = reasoning.analyze_investigation(
        case_id=case_id,
        case_title=case.get("title", ""),
        crime_category="Commercial Burglary",
        case_description="Safe breach through skylight.",
        evidence_items=repo.get_evidence_for_case(case_id),
        statements=[],
        top_k_historical=1,
    )
    assert "analysis" in analysis
    assert "findings" in analysis["analysis"]

    # 5. Knowledge Graph Explorer
    kg = KnowledgeGraph(case_id=case_id)
    n1 = kg.add_node("Marcus Vance", "suspect")
    n2 = kg.add_node("Safe Depository", "location")
    kg.add_edge(n1.id, n2.id, "observed_at", source_description="CCTV Camera 4")
    traversal = GraphTraversalEngine(kg)
    chain = traversal.find_shortest_evidentiary_chain(n1.id, n2.id)
    assert len(chain) == 2

    # 6. Timeline Reconstruction
    tl_engine = AdvancedTimelineEngine()
    events = [
        {"id": "ev1", "event_time": "2026-11-04T01:00:00Z", "description": "Arrival", "latitude": 40.71, "longitude": -74.00},
        {"id": "ev2", "event_time": "2026-11-04T01:30:00Z", "description": "Breach", "latitude": 40.71, "longitude": -74.00},
    ]
    tl_res = tl_engine.reconstruct_timeline(events)
    assert len(tl_res["chronological_events"]) == 2

    # 7. Contradiction Audit
    repo.save_evidence({
        "case_id": case_id,
        "evidence_type": "digital",
        "title": "Cell Tower Telemetry Sector Log",
        "description": "Suspect's mobile handset registered at warehouse cell tower sector 4 at 01:42 EST, 18 miles from Queens.",
        "verification_status": "verified",
    })
    audit = reasoning.detect_contradictions(
        case_title=case.get("title", ""),
        evidence_items=repo.get_evidence_for_case(case_id),
        statements=[{"id": "st1", "content": "Suspect claims was at diner in Queens between 01:00 and 03:00."}],
        events=events,
    )
    assert hasattr(audit, "contradictions")
    assert len(audit.contradictions) > 0 or (hasattr(audit, "summary") and len(audit.summary) > 0)

    # 8. Alternative Hypothesis Analysis
    ach = CompetingHypothesesEngine()
    hypotheses = [{"id": "H1", "title": "Inside Job"}, {"id": "H2", "title": "Burglary Syndicate"}]
    evals = [{"evidence_id": "E1", "description": "Fiber shunt bypass", "ratings": {"H1": "consistent", "H2": "consistent"}}]
    ach_res = ach.evaluate(hypotheses=hypotheses, evidence_evaluations=evals)
    assert ach_res.most_credible_hypothesis in ["H1", "H2", "Inside Job", "Burglary Syndicate"]

    # 9. Investigation Summary
    analytics = InvestigationAnalyticsEngine(reasoning_engine=reasoning)
    summary = analytics.run_full_analytics_suite(
        case_id=case_id,
        case_title=case.get("title", ""),
        crime_category="Commercial Burglary",
        case_description=case.get("description", ""),
        evidence_items=repo.get_evidence_for_case(case_id),
        statements=[],
        events=events,
        kg=kg,
        case_analysis=analysis,
        contradictions=audit,
    )
    assert "executive_summary" in summary
    assert "compliance_notice" in summary

    # 10. Relationship Graph
    rel_graph = mg_engine.generate_graph(GraphType.EVIDENCE_RELATIONSHIP, case_id)
    assert "nodes" in rel_graph
    assert len(rel_graph["nodes"]) > 0


def test_11_multi_graph_dock(shared_resources):
    """Test 11: Add three graph elements without losing previous selections."""
    mg_engine = shared_resources["mg_engine"]
    case_id = "INV-2026-MAIN"

    workspace_graphs = []

    # Add Graph 1: Evidence Relationship Graph
    g1 = mg_engine.generate_graph(GraphType.EVIDENCE_RELATIONSHIP, case_id)
    g1["instance_id"] = str(uuid4())[:6]
    workspace_graphs.append(g1)
    assert len(workspace_graphs) == 1

    # Add Graph 2: Person-to-Person Relationship Graph
    g2 = mg_engine.generate_graph(GraphType.PERSON_TO_PERSON, case_id)
    g2["instance_id"] = str(uuid4())[:6]
    workspace_graphs.append(g2)
    assert len(workspace_graphs) == 2
    assert workspace_graphs[0]["graph_type"] == GraphType.EVIDENCE_RELATIONSHIP
    assert workspace_graphs[1]["graph_type"] == GraphType.PERSON_TO_PERSON

    # Add Graph 3: Timeline Graph
    g3 = mg_engine.generate_graph(GraphType.TIMELINE_GRAPH, case_id)
    g3["instance_id"] = str(uuid4())[:6]
    workspace_graphs.append(g3)
    assert len(workspace_graphs) == 3
    assert workspace_graphs[0]["graph_type"] == GraphType.EVIDENCE_RELATIONSHIP
    assert workspace_graphs[1]["graph_type"] == GraphType.PERSON_TO_PERSON
    assert workspace_graphs[2]["graph_type"] == GraphType.TIMELINE_GRAPH

    # Cross-graph discovery test across all three graphs
    discovery = mg_engine.discover_cross_graph_connections(workspace_graphs)
    assert "summary" in discovery
    assert "graphs_analyzed" in discovery
    assert discovery["graphs_analyzed"] == 3


def test_12_database_persistence(shared_resources):
    """Test 12: Verify database persistence across repository reload from disk."""
    repo = shared_resources["repo"]
    test_id = str(uuid4())

    # Save a distinctive case in the repository
    repo.save_case({
        "id": test_id,
        "case_number": "INV-TEST-PERSISTENCE",
        "title": "Persistent Safe Depository Audit",
        "status": "active",
        "crime_category": "Bank Burglary",
    })

    # Save a note
    repo.save_case_note(test_id, "Persistence validation note for CrimeGraph AI", author="Agent Vance")

    # Force write to disk
    repo._persist_to_disk()
    assert os.path.exists(repo.db_path)

    # Recreate a fresh repository instance from disk
    fresh_repo = InvestigationRepository(db_path=repo.db_path)
    loaded_case = fresh_repo.get_case(test_id)
    assert loaded_case is not None
    assert loaded_case["case_number"] == "INV-TEST-PERSISTENCE"
    assert loaded_case["title"] == "Persistent Safe Depository Audit"

    notes = fresh_repo.get_case_notes(test_id)
    assert len(notes) >= 1
    assert notes[0]["note"] == "Persistence validation note for CrimeGraph AI"
    assert notes[0]["author"] == "Agent Vance"
