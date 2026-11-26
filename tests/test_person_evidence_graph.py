"""
Integration tests for Presentation Slides and Person-Wise Evidence Assessment Graph
in CrimeGraph AI.
"""

import pytest
from src.db.repository import InvestigationRepository
from src.knowledge_graph.person_evidence_graph import (
    PersonWiseEvidenceEngine,
    EvidenceCategoryWeight,
    PersonEvidenceAssessment,
)
from src.knowledge_graph.multi_graph import MultiGraphEngine, GraphType


@pytest.fixture
def repo(tmp_path):
    db_file = str(tmp_path / "test_crimegraph_pw.json")
    r = InvestigationRepository(db_path=db_file)
    return r


def test_01_person_wise_evidence_engine_initialization(repo):
    """Test engine initializes with repository and default weights."""
    weights = EvidenceCategoryWeight(forensic=30.0, contradiction_penalty=20.0)
    engine = PersonWiseEvidenceEngine(repo=repo, weights=weights)
    assert engine.weights.forensic == 30.0
    assert engine.weights.contradiction_penalty == 20.0


def test_02_presumption_of_innocence_guardrail(repo):
    """Ensure constitutional notice is attached and guilt probability is explicitly disclaimed."""
    c = repo.save_case({"title": "Test Heist", "crime_category": "Commercial Burglary"})
    p = repo.save_person({"name": "Suspect John Doe", "person_type": "suspect"})
    repo.link_person_to_case(c["id"], p["id"], "suspect")

    engine = PersonWiseEvidenceEngine(repo=repo)
    assessment = engine.assess_person(p["id"], c["id"])

    assert "NEVER constitutes proof of guilt" in assessment.legal_disclaimer
    assert "constitutional presumption of innocence" in assessment.legal_disclaimer.lower()


def test_03_insufficient_verified_evidence_handling(repo):
    """When no evidence links to a person, return insufficient evidence without fabricated scores."""
    c = repo.save_case({"title": "Test Heist", "crime_category": "Commercial Burglary"})
    p = repo.save_person({"name": "Uninvolved Bystander", "person_type": "witness"})
    repo.link_person_to_case(c["id"], p["id"], "witness")

    engine = PersonWiseEvidenceEngine(repo=repo)
    assessment = engine.assess_person(p["id"], c["id"])

    assert assessment.has_sufficient_evidence is False
    assert assessment.evidence_support_score == 0.0
    assert assessment.corroboration_tier == "Insufficient Data"
    assert "Insufficient verified evidence for assessment" in assessment.scoring_breakdown["status"]


def test_04_supporting_evidence_scoring_and_verification_multipliers(repo):
    """Test that verified evidence receives full weight while unverified receives 50% multiplier."""
    c = repo.save_case({"title": "Vault Break", "crime_category": "Bank Burglary"})
    p = repo.save_person({"name": "Marcus Vance", "person_type": "suspect"})
    repo.link_person_to_case(c["id"], p["id"], "suspect")

    # Add verified forensic evidence
    repo.save_evidence({
        "case_id": c["id"],
        "evidence_type": "forensic",
        "title": "AFIS Latent Print Match Marcus Vance",
        "description": "Latent print recovered from vault door matches right index finger of Marcus Vance.",
        "verification_status": "verified",
        "sha256_hash": "a"*64,
    })

    # Add unverified digital evidence
    repo.save_evidence({
        "case_id": c["id"],
        "evidence_type": "digital",
        "title": "Marcus Vance Cell Telemetry Lead",
        "description": "Preliminary cell tower dump with ping near depot.",
        "verification_status": "unverified",
        "sha256_hash": "b"*64,
    })

    engine = PersonWiseEvidenceEngine(repo=repo)
    assessment = engine.assess_person(p["id"], c["id"])

    assert assessment.has_sufficient_evidence is True
    assert len(assessment.supporting_evidence) >= 2

    # Check that verified gets full weight (25.0) and unverified gets 50% (7.5)
    ev_scores = {e["title"]: e["contribution_score"] for e in assessment.supporting_evidence}
    assert ev_scores["AFIS Latent Print Match Marcus Vance"] == 25.0
    assert ev_scores["Marcus Vance Cell Telemetry Lead"] == 7.5


def test_05_evidence_deduplication(repo):
    """Ensure identical evidence hashes are deduplicated and not counted twice."""
    c = repo.save_case({"title": "Depot Breach", "crime_category": "Commercial Burglary"})
    p = repo.save_person({"name": "Marcus Vance", "person_type": "suspect"})
    repo.link_person_to_case(c["id"], p["id"], "suspect")

    same_hash = "c"*64
    repo.save_evidence({
        "case_id": c["id"],
        "evidence_type": "physical",
        "title": "Marcus Vance Rotary Saw Blade",
        "description": "Saw blade found at crime scene.",
        "verification_status": "verified",
        "sha256_hash": same_hash,
    })
    repo.save_evidence({
        "case_id": c["id"],
        "evidence_type": "physical",
        "title": "Duplicate Upload of Marcus Vance Rotary Saw Blade",
        "description": "Saw blade found at crime scene.",
        "verification_status": "verified",
        "sha256_hash": same_hash,
    })

    engine = PersonWiseEvidenceEngine(repo=repo)
    assessment = engine.assess_person(p["id"], c["id"])

    # Should only count the unique hash once
    saw_items = [e for e in assessment.supporting_evidence if "saw blade" in e["title"].lower()]
    assert len(saw_items) == 1


def test_06_contradictions_and_penalties(repo):
    """Test that contradictory evidence deducts points transparently."""
    c = repo.save_case({"title": "Depot Breach", "crime_category": "Commercial Burglary"})
    p = repo.save_person({"name": "Marcus Vance", "person_type": "suspect"})
    repo.link_person_to_case(c["id"], p["id"], "suspect")

    repo.save_evidence({
        "case_id": c["id"],
        "evidence_type": "forensic",
        "title": "AFIS Match Marcus Vance",
        "description": "Print match on safe.",
        "verification_status": "verified",
        "sha256_hash": "d"*64,
    })

    # Add contradictory timeline event
    repo.save_event({
        "case_id": c["id"],
        "description": "Discrepancy: Marcus Vance claims alibi at diner, but cell telemetry contradicts this.",
    })

    engine = PersonWiseEvidenceEngine(repo=repo)
    assessment = engine.assess_person(p["id"], c["id"])

    assert len(assessment.contradictory_evidence) >= 1
    assert assessment.scoring_breakdown["contradiction_deductions"] > 0
    assert assessment.scoring_breakdown["gross_corroboration_points"] > assessment.scoring_breakdown["net_score"]


def test_07_missing_evidence_gaps(repo):
    """Test that missing evidence categories are flagged with investigative questions."""
    c = repo.save_case({"title": "Depot Breach", "crime_category": "Commercial Burglary"})
    p = repo.save_person({"name": "Marcus Vance", "person_type": "suspect"})
    repo.link_person_to_case(c["id"], p["id"], "suspect")

    # Add only testimonial evidence
    repo.save_evidence({
        "case_id": c["id"],
        "evidence_type": "testimonial",
        "title": "Statement referencing Marcus Vance",
        "description": "Witness saw Marcus Vance near loading dock.",
        "verification_status": "verified",
        "sha256_hash": "e"*64,
    })

    engine = PersonWiseEvidenceEngine(repo=repo)
    assessment = engine.assess_person(p["id"], c["id"])

    # Should flag missing forensic and missing digital evidence
    missing_items = [m["item"] for m in assessment.missing_evidence]
    assert any("Forensic" in item or "Metallurgical" in item for item in missing_items)
    assert any("Cellular" in item or "Digital" in item or "GPS" in item for item in missing_items)


def test_08_multi_person_comparison(repo):
    """Test side-by-side comparative matrix generation for multiple persons."""
    c = repo.save_case({"title": "Syndicate Case", "crime_category": "Commercial Burglary"})
    p1 = repo.save_person({"name": "Marcus Vance", "person_type": "suspect"})
    p2 = repo.save_person({"name": "Arthur Henderson", "person_type": "witness"})
    repo.link_person_to_case(c["id"], p1["id"], "suspect")
    repo.link_person_to_case(c["id"], p2["id"], "witness")

    repo.save_evidence({
        "case_id": c["id"],
        "evidence_type": "forensic",
        "title": "AFIS Match Marcus Vance",
        "description": "Latent print of Marcus Vance.",
        "verification_status": "verified",
        "sha256_hash": "f"*64,
    })

    engine = PersonWiseEvidenceEngine(repo=repo)
    comp = engine.generate_comparison([p1["id"], p2["id"]], c["id"])

    assert comp["compared_count"] == 2
    assert len(comp["profiles"]) == 2
    assert comp["profiles"][0]["person_name"] in ["Marcus Vance", "Arthur Henderson"]


def test_09_visjs_graph_data_generation(repo):
    """Test Vis.js node and edge network structure generation for person-wise evidence."""
    c = repo.save_case({"title": "Syndicate Case", "crime_category": "Commercial Burglary"})
    p = repo.save_person({"name": "Marcus Vance", "person_type": "suspect"})
    repo.link_person_to_case(c["id"], p["id"], "suspect")

    repo.save_evidence({
        "case_id": c["id"],
        "evidence_type": "forensic",
        "title": "AFIS Latent Marcus Vance",
        "description": "Print lift of Marcus Vance.",
        "verification_status": "verified",
        "sha256_hash": "g"*64,
    })

    engine = PersonWiseEvidenceEngine(repo=repo)
    g_data = engine.generate_graph_data(c["id"])

    assert "nodes" in g_data
    assert "edges" in g_data
    assert len(g_data["nodes"]) >= 2
    # Ensure person node exists
    person_nodes = [n for n in g_data["nodes"] if n["entity_type"] == "person"]
    assert len(person_nodes) >= 1
    assert "Marcus Vance" in person_nodes[0]["label"]


def test_10_multigraph_integration(repo):
    """Test MultiGraphEngine integrates the Person-Wise Evidence Assessment graph perspective."""
    c = repo.save_case({"title": "Syndicate Case", "crime_category": "Commercial Burglary"})
    mg = MultiGraphEngine(repo)

    assert GraphType.PERSON_WISE_EVIDENCE in GraphType.ALL
    graph = mg.generate_graph(GraphType.PERSON_WISE_EVIDENCE, c["id"])

    assert graph["graph_type"] == GraphType.PERSON_WISE_EVIDENCE
    assert "nodes" in graph
    assert "edges" in graph
