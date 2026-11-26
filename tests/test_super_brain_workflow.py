"""
Comprehensive Integration Tests for CrimeGraph AI Super Brain Unified System.
"""

import pytest
from src.db.repository import InvestigationRepository
from src.intelligence.super_brain import (
    CrimeGraphAISuperBrain,
    SuperBrainFindingResult,
    EvidenceCitation,
    get_super_brain,
)


@pytest.fixture
def repo(tmp_path):
    db_file = str(tmp_path / "test_super_brain_db.json")
    r = InvestigationRepository(db_path=db_file)
    return r


def test_01_super_brain_initialization(repo):
    """Verify Super Brain initializes with repository and sub-engines."""
    sb = CrimeGraphAISuperBrain(repo=repo)
    assert sb.repo is not None
    assert sb.retriever is not None
    assert sb.reasoning is not None
    assert sb.timeline is not None
    assert sb.person_engine is not None
    assert sb.hypotheses is not None
    assert sb.copilot is not None


def test_02_super_brain_query_connected_findings(repo):
    """Test full multi-engine query orchestration and connected findings output."""
    c = repo.save_case({
        "case_number": "INV-2026-TEST",
        "title": "Commercial Depot Intrusion",
        "crime_category": "Commercial Burglary",
        "description": "Safe breached using hydraulic saw; fiber optics bypassed.",
    })
    case_id = c["id"]

    # Register physical and forensic exhibits
    repo.save_evidence({
        "case_id": case_id,
        "evidence_type": "forensic",
        "title": "AFIS Latent Lift Match Marcus Vance",
        "description": "Latent print on safe spindle.",
        "verification_status": "verified",
        "sha256_hash": "a" * 64,
        "metadata": {"source_file": "AFIS_Lab_Docket.pdf", "page_number": 4},
    })
    repo.save_evidence({
        "case_id": case_id,
        "evidence_type": "digital",
        "title": "Cell Tower Telemetry Dump",
        "description": "Suspect device registered near warehouse.",
        "verification_status": "verified",
        "sha256_hash": "b" * 64,
        "metadata": {"source_file": "Carrier_Subpoena_CDR.csv", "page_number": 12},
    })

    sb = CrimeGraphAISuperBrain(repo=repo)
    result = sb.query_super_brain(
        query="Synthesize suspect movements and evaluate alibi veracity",
        case_id=case_id,
        include_historical=True,
    )

    assert isinstance(result, SuperBrainFindingResult)
    assert result.case_id == case_id
    assert result.case_number == "INV-2026-TEST"
    assert len(result.executive_synthesis) > 100
    assert result.confidence_score >= 0.70

    # Verify connected evidence citations
    assert len(result.evidence_citations) >= 2
    for cit in result.evidence_citations:
        assert isinstance(cit, EvidenceCitation)
        assert cit.exhibit_id != ""
        assert cit.source_document != ""
        assert cit.page_number >= 1
        assert len(cit.sha256_hash) >= 16

    # Verify entity links
    assert len(result.entity_links) >= 1
    assert any("Marcus Vance" in e["entity"] for e in result.entity_links)

    # Verify timeline findings & contradiction checks
    assert len(result.timeline_findings) >= 1
    assert len(result.contradictions) >= 1

    # Verify actionable investigative steps
    assert len(result.investigative_actions) >= 2


def test_03_zero_raw_prompts_or_code_in_super_brain_output(repo):
    """Ensure the Super Brain output contains purely investigative analysis with no raw prompts or code."""
    c = repo.save_case({"title": "Test Heist", "crime_category": "Commercial Burglary"})
    sb = CrimeGraphAISuperBrain(repo=repo)

    result = sb.query_super_brain("Analyze the breach pattern", c["id"])

    forbidden_patterns = [
        "prompt:",
        "system prompt",
        "```python",
        "def query_super_brain",
        "return {",
        "pydantic",
        "temperature=",
        "SELECT * FROM",
    ]

    for pat in forbidden_patterns:
        assert pat.lower() not in result.executive_synthesis.lower()
        for act in result.investigative_actions:
            assert pat.lower() not in act.lower()


def test_04_constitutional_presumption_of_innocence_guardrail(repo):
    """Verify that every Super Brain result enforces the constitutional notice."""
    c = repo.save_case({"title": "Test Infiltration", "crime_category": "Bank Burglary"})
    sb = CrimeGraphAISuperBrain(repo=repo)
    res = sb.query_super_brain("Evaluate suspect culpability", c["id"])

    assert "CONSTITUTIONAL SAFEGUARD" in res.constitutional_notice
    assert "presumption of innocence" in res.constitutional_notice.lower()


def test_05_singleton_super_brain_accessor():
    """Verify get_super_brain returns a valid singleton."""
    sb1 = get_super_brain()
    sb2 = get_super_brain()
    assert sb1 is sb2
    assert isinstance(sb1, CrimeGraphAISuperBrain)


def test_06_super_brain_unifies_all_eleven_modules(repo):
    """Verify that Super Brain unifies all 11 investigation modules through a single interface."""
    c = repo.save_case({
        "case_number": "INV-2026-UNIFIED",
        "title": "Operation Midnight Shadow Vault Intrusion",
        "crime_category": "Bank Burglary",
        "description": "Vault floor breached via underground utility tunnel; seismic sensors suppressed.",
    })
    sb = CrimeGraphAISuperBrain(repo=repo)

    # Verify all 11 internal sub-engines are initialized
    assert sb.repo is not None             # MOD-01 & MOD-02
    assert sb.retriever is not None        # MOD-03
    assert sb.reasoning is not None        # MOD-04
    assert sb.timeline is not None         # MOD-06
    assert sb.person_engine is not None    # MOD-10
    assert sb.hypotheses is not None       # MOD-08
    assert sb.learning_engine is not None  # MOD-11
    assert sb.copilot is not None          # Cross-module assistant

    res = sb.query_super_brain("Analyze the seismic sensor suppression and tunnel entry pattern", c["id"])

    # Verify all 11 modules are orchestrated and listed
    assert len(res.modules_orchestrated) == 11
    expected_module_codes = ["MOD-01", "MOD-02", "MOD-03", "MOD-04", "MOD-05", "MOD-06", "MOD-07", "MOD-08", "MOD-09", "MOD-10", "MOD-11"]
    for code in expected_module_codes:
        assert any(code in m for m in res.modules_orchestrated), f"Missing orchestration for {code}"

    # Verify continuous learning outputs
    assert len(res.continuous_learning_insights) >= 1
    assert len(res.learning_graph_connections) >= 1
    for cl in res.learning_graph_connections:
        assert "target_case" in cl
        assert "confidence" in cl

    # Verify dictionary serialization
    d = res.to_dict()
    assert "modules_orchestrated" in d
    assert "continuous_learning_insights" in d
    assert "learning_graph_connections" in d
    assert "evidence_citations" in d
    assert "executive_synthesis" in d
