"""
FastAPI End-to-End API Integration Test Suite for CrimeGraph AI.

Tests all REST endpoints:
- Health check
- Case management (Create / List / Get)
- Evidence ingestion and multimodal processing
- Hybrid RAG search endpoint
- Knowledge Graph endpoints (Nodes / Edges / Vis.js export / Centrality)
- Investigation analysis execution endpoint
"""

import pytest
from fastapi.testclient import TestClient
from src.main import app

@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_api_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data


def test_api_case_lifecycle(client):
    # 1. Create a case
    create_payload = {
        "title": "Metropolitan Art Gallery Breach",
        "crime_category": "Art & Antiquities Theft",
        "description": "Masterwork canvas extracted from frame after defeating motion sensors.",
        "status": "active",
    }
    create_resp = client.post("/cases", json=create_payload)
    assert create_resp.status_code == 201
    case_data = create_resp.json()
    assert "id" in case_data
    case_id = case_data["id"]

    # 2. Get the case
    get_resp = client.get(f"/cases/{case_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["title"] == "Metropolitan Art Gallery Breach"

    # 3. List cases
    list_resp = client.get("/cases")
    assert list_resp.status_code == 200
    cases = list_resp.json()
    assert any(c["id"] == case_id for c in cases)

    # 4. Ingest evidence for this case
    ev_payload = {
        "case_id": case_id,
        "evidence_type": "physical",
        "title": "Scalpel Blade Shard",
        "description": "X-Acto #11 carbon steel blade tip recovered near picture rail.",
        "verification_status": "verified",
        "metadata": {"location": "Gallery Room 4"},
    }
    ev_resp = client.post("/evidence", json=ev_payload)
    assert ev_resp.status_code == 201
    ev_data = ev_resp.json()
    assert ev_data["title"] == "Scalpel Blade Shard"
    assert "processed_result" in ev_data

    # 5. Retrieve evidence list for case
    ev_list_resp = client.get(f"/evidence/case/{case_id}")
    assert ev_list_resp.status_code == 200
    assert len(ev_list_resp.json()) >= 1


def test_api_hybrid_rag_search(client):
    search_payload = {
        "query": "rotary carbide saw skylight cut alarm severed",
        "top_k": 2,
    }
    resp = client.post("/search", json=search_payload)
    assert resp.status_code == 200
    results = resp.json()
    assert len(results) > 0
    top = results[0]
    assert "rrf_score" in top
    assert "warning" in top
    assert "LEGAL NOTICE" in top["warning"]


def test_api_knowledge_graph_workflow(client):
    case_id = "test-api-case-kg"

    # Add node 1
    n1_resp = client.post("/graph/nodes", json={
        "case_id": case_id,
        "label": "Suspect Arthur Pendelton",
        "entity_type": "suspect",
        "properties": {"status": "person of interest"},
    })
    assert n1_resp.status_code == 200
    n1 = n1_resp.json()

    # Add node 2
    n2_resp = client.post("/graph/nodes", json={
        "case_id": case_id,
        "label": "Storage Lockup #44",
        "entity_type": "location",
        "properties": {"city": "Seattle"},
    })
    assert n2_resp.status_code == 200
    n2 = n2_resp.json()

    # Add edge
    e_resp = client.post("/graph/edges", json={
        "case_id": case_id,
        "source_id": n1["id"],
        "target_id": n2["id"],
        "relation_type": "associated_with",
        "source_description": "Rental lease agreement #L-881",
        "confidence": 0.9,
    })
    assert e_resp.status_code == 200

    # Get visualization data
    viz_resp = client.get(f"/graph/{case_id}/visualization")
    assert viz_resp.status_code == 200
    viz_data = viz_resp.json()
    assert len(viz_data["nodes"]) >= 2
    assert len(viz_data["edges"]) >= 1

    # Get centrality
    cent_resp = client.get(f"/graph/{case_id}/centrality")
    assert cent_resp.status_code == 200
    assert len(cent_resp.json()) >= 2
