"""
Tests for Case Import into Database Memory and Cross-Case Solving Intelligence.
"""

from __future__ import annotations

import os
import sys

# Ensure repo root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.db.repository import get_repository
from src.learning.engine import ContinuousInvestigationLearningEngine
from src.rag.hybrid_retriever import HybridRetriever


def test_case_import_stores_in_database_and_solves_other_cases():
    repo = get_repository()
    retriever = HybridRetriever()
    engine = ContinuousInvestigationLearningEngine(repo=repo)

    # 1. Seed an active target case that has an unsolved commercial vault burglary
    target_case = repo.save_case({
        "case_number": "INV-TEST-VAULT-99",
        "title": "Metropolitan Treasury Depository Infiltration",
        "crime_category": "Commercial Burglary",
        "description": "Suspects accessed the facility via rooftop skylight cut. Hydraulic wedge spreader used on safe perimeter. Fiber optic bypass detected.",
        "status": "active",
    })
    target_id = target_case["id"]

    # 2. Prepare an imported case dossier (historical precedent from another jurisdiction)
    sample_docket_text = """
    OFFICIAL POLICE DOSSIER: OPERATION ROOFTOP SPINDLE
    Docket: HC-2023-0881
    Jurisdiction: State Criminal Division
    Title: Industrial Precious Metals Depository Breach
    Category: Commercial Burglary
    Outcome: Solved - Two suspects convicted on hydraulic toolmark serrations and cellular ping corroboration.
    
    Narrative:
    Perpetrators gained entry through a reinforced rooftop skylight by cutting the metal frame.
    A hydraulic wedge cutter was used to force open the security vault door.
    Fiber optic alarm sensors were tampered with using specialized bypass shunts.
    Suspect Marcus Vance and Julian Thorne were arrested with carbide drill bits and hydraulic tools.
    """

    docket_bytes = sample_docket_text.strip().encode("utf-8")
    filename = "Operation_Rooftop_Spindle_Dossier.txt"

    # 3. Execute the Case Import Engine
    import_result = engine.import_case_into_database_and_solve(
        file_bytes=docket_bytes,
        filename=filename,
        case_title="Industrial Precious Metals Depository Breach",
        case_number="HC-2023-0881",
        crime_category="Commercial Burglary",
        modus_operandi="Rooftop skylight cut, hydraulic wedge cutter breach, fiber optic alarm shunt bypass.",
        outcome="Solved - Two suspects convicted on toolmarks",
        retriever=retriever,
    )

    # 4. Assertions on Database Persistence (Storing so it remembers)
    imported_id = import_result["case_id"]
    assert imported_id is not None
    assert import_result["case_number"] == "HC-2023-0881"
    assert import_result["title"] == "Industrial Precious Metals Depository Breach"

    # Verify record in active/historical cases database
    db_case = repo.get_case(imported_id)
    assert db_case is not None
    assert db_case["case_number"] == "HC-2023-0881"

    db_hist_case = repo.get_historical_case(imported_id)
    assert db_hist_case is not None
    assert "hydraulic" in db_hist_case.get("modus_operandi", "").lower() or "rooftop" in db_hist_case.get("modus_operandi", "").lower()

    # Verify evidence exhibit stored with SHA-256 custody hash
    evidence_items = repo.get_evidence_for_case(imported_id)
    assert len(evidence_items) >= 1
    assert evidence_items[0]["sha256_hash"] == import_result["sha256_hash"]

    # Verify entities extracted and stored
    entities = repo.get_extracted_entities(case_id=imported_id)
    assert len(entities) >= 1

    # Verify neural embedding stored in memory
    embeddings = repo.get_evidence_embeddings(case_id=imported_id)
    assert len(embeddings) >= 1

    # Verify indexed in HybridRetriever
    assert imported_id in retriever._cases

    # 5. Assertions on Cross-Case Solving Intelligence (Uses data to solve other cases)
    solving_leads = import_result["solving_leads"]
    assert len(solving_leads) >= 1

    # Find the lead corresponding to our target case
    matched_lead = next((lead for lead in solving_leads if lead["target_case_id"] == target_id), None)
    assert matched_lead is not None, f"Expected target case {target_id} to be identified by cross-case solver"
    assert matched_lead["target_case_number"] == "INV-TEST-VAULT-99"
    assert matched_lead["similarity_pct"] >= 50.0

    # Verify shared tactical signatures detected
    assert len(matched_lead["shared_tactics"]) >= 1

    # Verify concrete investigative solution provided
    assert "SOLVER INSIGHT" in matched_lead["investigative_solution"]
    assert len(matched_lead["recommendations"]) >= 1

    # Verify knowledge relationship edge established in database
    relationships = repo.get_knowledge_relationships()
    link_found = any(
        r.get("source_case_id") == imported_id and r.get("relationship_type") == "CASE_SIMILAR_TO_CASE"
        for r in relationships
    )
    assert link_found, "CASE_SIMILAR_TO_CASE relationship edge should be persisted in database"
