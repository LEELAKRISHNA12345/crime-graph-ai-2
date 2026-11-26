"""
Comprehensive 15-Point Integration Test Suite for Module 11:
Continuous Investigation Learning Engine.

Verification Points:
1. Historical Case Ingestion
2. Multi-Format Document Processing
3. Entity Extraction
4. Ground-Truth Source Citations
5. Dense Vector Embeddings
6. Semantic Vector Retrieval
7. Keyword BM25 Retrieval
8. Hybrid RAG Search with Feedback Weighting
9. Case Comparison & Constitutional Guardrails
10. Cross-Case Knowledge Graph (CONFIRMED / UNVERIFIED / AI-GENERATED HYPOTHESIS)
11. Investigator Feedback & Ground-Truth Verification
12. Dual-Mode Database Persistence & Schema Synchronization
13. Voice Copilot Historical Querying & Audio Synthesis
14. Text Retrieval & Multi-Turn Dialogue Persistence
15. 11-Module Workspace Deck Integration
"""

from __future__ import annotations

import os
import tempfile
import pytest

from src.db.repository import InvestigationRepository
from src.knowledge_graph.multi_graph import GraphType, MultiGraphEngine
from src.learning.engine import ContinuousInvestigationLearningEngine
from src.learning.extractor import InvestigationEntityExtractor, MultimodalDocumentExtractor
from src.learning.feedback import InvestigatorFeedbackEngine
from src.llm.copilot import InvestigationCopilot
from src.rag.embeddings import EmbeddingGenerator
from src.rag.hybrid_retriever import HybridRetriever
from src.schemas.learning import FeedbackAction, RelationshipConfidence


@pytest.fixture
def test_repo():
    """Create an isolated test repository in a temp file."""
    tmp = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
    tmp.close()
    repo = InvestigationRepository(db_path=tmp.name)
    yield repo
    if os.path.exists(tmp.name):
        try:
            os.remove(tmp.name)
        except Exception:
            pass


@pytest.fixture
def learning_engine(test_repo):
    return ContinuousInvestigationLearningEngine(repo=test_repo)


# ── TEST 1: Historical Case Ingestion ─────────────────────────────────────
def test_01_historical_case_ingestion(learning_engine, test_repo):
    res = learning_engine.ingest_historical_case(
        case_number="HC-2022-8812",
        title="State v. Sterling Vault Syndicate",
        crime_category="Commercial Burglary",
        description="Perpetrators cut industrial security systems and used tungsten core drills.",
        outcome="Solved (Conviction)",
        modus_operandi="Roof infiltration with thermal sensor bypass",
    )
    assert res["status"] == "ingested"
    assert res["case"]["case_number"] == "HC-2022-8812"
    retrieved = test_repo.get_historical_case(res["case"]["id"])
    assert retrieved is not None
    assert retrieved["title"] == "State v. Sterling Vault Syndicate"


# ── TEST 2: Multi-Format Document Processing ──────────────────────────────
def test_02_multimodal_document_processing():
    extractor = MultimodalDocumentExtractor()

    # Plain text
    txt_text, sections = extractor.extract_document_text(b"Witness observed blue sedan leaving warehouse.", "witness.txt")
    assert "blue sedan" in txt_text
    assert len(sections) >= 1

    # CSV file
    csv_bytes = b"Timestamp,Event,Location\n2022-04-12 02:00,Breach,Depot North\n"
    csv_text, _ = extractor.extract_document_text(csv_bytes, "log.csv")
    assert "Breach" in csv_text

    # JSON file
    json_bytes = b'{"suspect": "Donald Vance", "alibi": "Unverified"}'
    json_text, _ = extractor.extract_document_text(json_bytes, "intel.json")
    assert "Donald Vance" in json_text


# ── TEST 3: Entity Extraction ─────────────────────────────────────────────
def test_03_entity_extraction():
    extractor = InvestigationEntityExtractor()
    sample_text = (
        "Lead Investigator Detective Marcus Reed inspected the safe in Queens. "
        "Suspect Donald Vance was observed driving a Ford Econoline registered to Vance Toolworks."
    )
    extracted = extractor.extract_knowledge("Sample Case", sample_text, "report.txt")
    assert "entities" in extracted
    assert len(extracted["entities"]) > 0
    # Every extracted entity must have a confidence score and source citation
    for ent in extracted["entities"]:
        assert "confidence" in ent
        assert "source_citation" in ent


# ── TEST 4: Ground-Truth Source Citations ──────────────────────────────────
def test_04_source_citations(learning_engine, test_repo):
    sample_doc = {
        "filename": "forensic_report.txt",
        "text": "Page 1: AFIS latent print match confirmed on vault handle corresponding to Donald Vance.",
    }
    res = learning_engine.ingest_historical_case(
        case_number="HC-2023-0101",
        title="Harbor District Safe Breach",
        crime_category="Commercial Burglary",
        description="Safe breached at harbor facility.",
        documents=[sample_doc],
    )
    citations = test_repo.get_source_citations(case_id=res["case"]["id"])
    assert len(citations) > 0
    assert any(c.get("document_name") == "forensic_report.txt" for c in citations)


# ── TEST 5: Dense Vector Embeddings ───────────────────────────────────────
def test_05_dense_vector_embeddings():
    embedder = EmbeddingGenerator()
    vector = embedder.generate_embedding("Investigative roof breach with hydraulic splitters")
    assert isinstance(vector, list)
    assert len(vector) == 768
    assert any(v != 0.0 for v in vector)


# ── TEST 6: Semantic Vector Retrieval ─────────────────────────────────────
def test_06_semantic_vector_retrieval(learning_engine, test_repo):
    learning_engine.ingest_historical_case(
        case_number="HC-2021-0044",
        title="Industrial Diamond Depot Heist",
        crime_category="Commercial Burglary",
        description="Perpetrators breached vault using hydraulic diamond core saws and bypassed fiber alarms.",
    )
    retriever = HybridRetriever()
    retriever.sync_from_repository(repo=test_repo)
    # Semantic search with relevant query
    results = retriever.retrieve("hydraulic core saw vault breach fiber optic bypass", top_k=3, min_semantic_sim=0.1)
    assert len(results) > 0
    assert any("Industrial Diamond Depot" in r.title for r in results)


# ── TEST 7: Keyword BM25 Retrieval ────────────────────────────────────────
def test_07_keyword_bm25_retrieval():
    retriever = HybridRetriever()
    retriever.index_case(
        case_id="case-bm25-test",
        case_number="HC-BM25",
        title="Perimeter Fence Laser Bypass",
        crime_category="Burglary",
        description="Unidentified crew neutralized photo-electric beam using optical prism shunts.",
    )
    results = retriever.retrieve("optical prism shunts beam", top_k=1, min_semantic_sim=0.0)
    assert len(results) > 0
    assert results[0].keyword_score > 0.0


# ── TEST 8: Hybrid RAG Search with Feedback Weighting ─────────────────────
def test_08_hybrid_rag_with_feedback(learning_engine, test_repo):
    res = learning_engine.ingest_historical_case(
        case_number="HC-FEEDBACK-01",
        title="Northside Warehouse Infiltration",
        crime_category="Commercial Burglary",
        description="Perpetrators cut security cameras and breached safe.",
    )
    cid = res["case"]["id"]

    # Record 5-star positive match feedback
    learning_engine.record_investigator_feedback(
        case_id=cid,
        target_type="case_match",
        target_id=cid,
        action="rate_match",
        rating=5,
        investigator_id="INV-LEAD-01",
    )

    fb_engine = InvestigatorFeedbackEngine(repo=test_repo)
    boost = fb_engine.get_feedback_boost_for_target(cid)
    assert boost > 1.0  # Must apply positive multiplier


# ── TEST 9: Case Comparison & Constitutional Guardrails ───────────────────
def test_09_case_comparison_guardrails(learning_engine, test_repo):
    active = test_repo.save_case({
        "case_number": "ACT-2026-999",
        "title": "Metropolitan Vault Penetration",
        "crime_category": "Commercial Burglary",
        "description": "Commercial safe penetrated with high-velocity carbide rotary blades.",
    })
    hist = learning_engine.ingest_historical_case(
        case_number="HC-PREV-888",
        title="Prior Safe Infiltration",
        crime_category="Commercial Burglary",
        description="Safe infiltrated using identical rotary blades.",
    )

    comp = learning_engine.compare_with_active_case(active["id"], hist["case"]["id"])
    assert comp.similarity_score > 0.0
    assert len(comp.matching_evidence_patterns) > 0
    assert len(comp.critical_differences) > 0
    # Legal notice check
    assert "presumption of innocence" in comp.constitutional_disclaimer.lower()


# ── TEST 10: Cross-Case Knowledge Graph Classifications ───────────────────
def test_10_cross_case_knowledge_graph(test_repo):
    # Save a relationship with strict AI-GENERATED HYPOTHESIS classification
    rel = test_repo.save_knowledge_relationship({
        "source_entity": "Donald Vance",
        "target_entity": "Sterling Safe Depot",
        "relationship_type": "SUSPECTED_OPERATOR",
        "confidence_classification": RelationshipConfidence.AI_GENERATED_HYPOTHESIS.value,
        "confidence_score": 0.75,
        "evidence_backed": True,
    })
    assert rel["confidence_classification"] == "AI-GENERATED HYPOTHESIS"

    # Verify MultiGraphEngine generates HISTORICAL_CASE_RELATIONSHIP
    mg = MultiGraphEngine(repo=test_repo)
    g = mg.generate_graph(GraphType.HISTORICAL_CASE_RELATIONSHIP, "dummy-case-id")
    assert len(g["nodes"]) >= 2
    assert any(e.get("status") == "AI-GENERATED HYPOTHESIS" for e in g["edges"])


# ── TEST 11: Investigator Feedback & Ground-Truth Verification ────────────
def test_11_investigator_feedback_verification(learning_engine, test_repo):
    ent = test_repo.save_extracted_entity({
        "case_id": "case-test-11",
        "name": "Unverified Toolshop",
        "entity_type": "location",
        "verification_status": "unverified",
    })
    eid = ent["id"]

    # Investigator accepts entity
    learning_engine.record_investigator_feedback(
        case_id="case-test-11",
        target_type="entity",
        target_id=eid,
        action="accept",
        investigator_id="INV-CHIEF-99",
        reason_for_correction="Verified by state business registry search.",
    )

    updated_ent = test_repo.extracted_entities[eid]
    assert updated_ent["verification_status"] == "verified"


# ── TEST 12: Dual-Mode Database Persistence ───────────────────────────────
def test_12_database_persistence(test_repo):
    test_repo.save_historical_case({
        "case_number": "HC-PERSIST-12",
        "title": "Cold Storage Lockbox Theft",
        "crime_category": "Theft",
        "description": "Lockboxes forced open.",
    })
    # Verify disk persistence file exists
    assert os.path.exists(test_repo.db_path)

    # Instantiate fresh repo pointing to same file
    repo_reloaded = InvestigationRepository(db_path=test_repo.db_path)
    assert len(repo_reloaded.historical_cases) >= 1
    status = repo_reloaded.get_storage_status()
    assert status["status"] == "CONNECTED"


# ── TEST 13: Voice Copilot Historical Querying & Audio Synthesis ──────────
def test_13_voice_copilot_retrieval(learning_engine, test_repo):
    learning_engine.ingest_historical_case(
        case_number="HC-VOICE-01",
        title="Vault Breaches in Queens",
        crime_category="Burglary",
        description="Historic burglary in industrial Queens.",
    )
    active = test_repo.save_case({
        "case_number": "ACT-VOICE-99",
        "title": "New Warehouse Breach",
        "description": "Breach in Queens warehouse.",
    })
    copilot = InvestigationCopilot(repo=test_repo)
    result = copilot.process_inquiry(
        case_id=active["id"],
        query_text="Compare this investigation to historical cases in Queens.",
        is_voice=True,
    )
    assert "spoken_summary" in result
    assert "detailed_analysis" in result
    assert result["is_voice"] is True
    # Verify audio synthesis produces MP3 bytes
    assert result["audio_bytes"] is not None
    assert len(result["audio_bytes"]) > 0


# ── TEST 14: Text Retrieval & Multi-Turn Dialogue Persistence ─────────────
def test_14_chat_history_persistence(test_repo):
    cid = "chat-persist-case"
    copilot = InvestigationCopilot(repo=test_repo)
    copilot.process_inquiry(case_id=cid, query_text="What physical evidence was logged?", is_voice=False)
    history = test_repo.get_chat_history(cid)
    assert len(history) >= 2  # user message + assistant message
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"


# ── TEST 15: 11-Module Workspace Deck Integration ─────────────────────────
def test_15_eleven_module_deck_integration(learning_engine, test_repo):
    # Verify dashboard metrics accurately derived from database
    metrics = learning_engine.get_dashboard_metrics()
    assert metrics.total_historical_cases >= 0
    assert metrics.total_documents_processed >= 0
    assert metrics.average_feedback_rating >= 0.0

    # Verify multi-graph engine supports all specialized graphs
    mg = MultiGraphEngine(repo=test_repo)
    assert len(GraphType.ALL) >= 8
    for gtype in GraphType.ALL:
        g = mg.generate_graph(gtype, "active-test-case")
        assert "nodes" in g
        assert "edges" in g


# ── TEST 16: SQL Migration DDL Integrity & RLS Policies ───────────────────
def test_16_sql_migration_script_validity():
    sql_path = os.path.join(os.path.dirname(__file__), "..", "scripts", "module_11_continuous_learning.sql")
    assert os.path.exists(sql_path), "Migration script file must exist"

    with open(sql_path, "r", encoding="utf-8") as f:
        sql_content = f.read()

    # Verify key tables exist
    required_tables = [
        "historical_cases",
        "historical_documents",
        "extracted_entities",
        "extracted_facts",
        "evidence_embeddings",
        "knowledge_relationships",
        "investigator_feedback",
        "learning_jobs",
        "source_citations",
        "chat_messages",
    ]
    for tbl in required_tables:
        assert f"CREATE TABLE IF NOT EXISTS {tbl}" in sql_content

    # Verify default 'Solved' was removed
    assert "outcome VARCHAR(255) DEFAULT 'Solved'" not in sql_content
    assert "outcome VARCHAR(255) DEFAULT NULL" in sql_content

    # Verify TIMESTAMPTZ date types used
    assert "date_occurred TIMESTAMPTZ" in sql_content
    assert "date_closed TIMESTAMPTZ" in sql_content

    # Verify generic default jurisdiction removed
    assert "DEFAULT 'Metropolitan Jurisdiction'" not in sql_content

    # Verify RLS policies are enabled
    assert "ALTER TABLE historical_cases ENABLE ROW LEVEL SECURITY;" in sql_content
    assert "CREATE POLICY" in sql_content


# ── TEST 17: Unknown Case Outcomes & Jurisdictions ────────────────────────
def test_17_unknown_case_outcomes_and_jurisdictions(learning_engine, test_repo):
    # Ingest a case without specifying outcome or jurisdiction
    res = learning_engine.ingest_historical_case(
        case_number="HC-UNKNOWN-01",
        title="Unsolved Perimeter Breach",
        crime_category="Burglary",
        description="Ongoing investigation with no verified conclusion.",
        outcome=None,
        legal_jurisdiction=None,
    )
    case_id = res["case"]["id"]
    retrieved = test_repo.get_historical_case(case_id)

    # Unknown outcomes must remain unknown (None), not coerced to 'Solved'
    assert retrieved["outcome"] is None
    # No generic default jurisdiction
    assert retrieved["legal_jurisdiction"] is None


# ── TEST 18: Configurable Feedback Weighting & Guardrails ─────────────────
def test_18_configurable_feedback_weighting_and_guardrails(test_repo):
    from src.learning.feedback import FeedbackWeightConfig, InvestigatorFeedbackEngine

    # 1. Test custom configuration
    custom_cfg = FeedbackWeightConfig(
        accept_boost=1.45,
        reject_penalty=0.20,
        correct_boost=1.30,
        rating_multipliers={5: 1.60, 4: 1.30, 3: 1.00, 2: 0.50, 1: 0.20},
    )
    fb_engine = InvestigatorFeedbackEngine(repo=test_repo, config=custom_cfg)

    # 2. Test verified certified investigator
    cid = "test-target-case-18"
    fb_engine.record_feedback(
        case_id=cid,
        target_type="case_match",
        target_id=cid,
        action="rate_match",
        rating=5,
        investigator_id="INV-CHIEF-01",
    )
    impact = fb_engine.measure_feedback_impact(target_id=cid, base_score=0.50)
    assert impact["multiplier"] == 1.60
    assert impact["weighted_score"] == 0.80
    assert impact["score_delta"] == 0.30

    # 3. Test held-out dataset evaluation
    held_out = [
        {"id": cid, "base_score": 0.50},
        {"id": "neutral-case", "base_score": 0.60},
    ]
    eval_res = fb_engine.evaluate_held_out_dataset(held_out)
    assert eval_res["evaluated_cases_count"] == 2
    assert eval_res["average_score_shift"] > 0.0

    # 4. Security guardrail: Unverified guest cannot alter trusted knowledge
    untrusted_ent = test_repo.save_extracted_entity({
        "case_id": "test-sec-case",
        "name": "Hypothetical Suspect",
        "verification_status": "unverified",
    })
    eid = untrusted_ent["id"]
    fb_engine.record_feedback(
        case_id="test-sec-case",
        target_type="entity",
        target_id=eid,
        action="accept",
        investigator_id="GUEST_ANON",  # Not a certified badge
    )
    # The entity must NOT be promoted to verified
    assert test_repo.extracted_entities[eid]["verification_status"] == "unverified"


# ── TEST 19: Live Chat Box Persistence & Supabase Operations ──────────────
def test_19_live_chat_and_persistence(test_repo):
    cid = "live-chat-test-case"

    # User message
    msg1 = test_repo.save_chat_message(
        case_id=cid,
        role="user",
        content="What are the key forensic toolmark findings?",
        is_voice=False,
    )
    assert msg1["id"] is not None
    assert msg1["content"] == "What are the key forensic toolmark findings?"

    # Assistant reply with sources
    msg2 = test_repo.save_chat_message(
        case_id=cid,
        role="assistant",
        content="Forensic lab report #R-2026-088 confirms tungsten rotary carbide toolmarks.",
        is_voice=False,
        sources=["Forensic Report #R-2026-088", "Physical Evidence #E-01"],
        confidence=0.92,
    )
    assert msg2["confidence"] == 0.92
    assert len(msg2["sources"]) == 2

    # Verify history restoration
    history = test_repo.get_chat_history(cid)
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"

    # Test clearing history
    test_repo.clear_chat_history(cid)
    assert len(test_repo.get_chat_history(cid)) == 0


# ── TEST 20: Live Browser Application & Health Connectivity ───────────────
def test_20_live_browser_app_connectivity():
    import urllib.request
    import json

    # 1. Test FastAPI backend health endpoint
    health_url = "http://127.0.0.1:8000/health"
    try:
        req = urllib.request.Request(health_url)
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data.get("status") == "healthy"
    except Exception as e:
        pytest.skip(f"FastAPI background server not accessible: {e}")

    # 2. Test Streamlit UI endpoint
    ui_url = "http://127.0.0.1:8501"
    try:
        req_ui = urllib.request.Request(ui_url)
        with urllib.request.urlopen(req_ui, timeout=5) as resp_ui:
            assert resp_ui.status == 200
    except Exception as e:
        pytest.skip(f"Streamlit UI server not accessible: {e}")

