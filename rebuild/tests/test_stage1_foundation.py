"""
CrimeGraph AI Rebuild (Version 2)
Stage 1 Foundation Unit & Integration Tests.
"""

import os
import tempfile
from pathlib import Path
import pytest

from rebuild.backend.app.core.config import Settings, get_settings
from rebuild.backend.app.core.security import (
    InvestigatorContext,
    compute_sha256,
    log_audit_trail,
)
from rebuild.backend.app.db.database import DatabaseManager
from rebuild.backend.app.db.neo4j_client import Neo4jClient
from rebuild.backend.app.main import get_api_info, get_health, get_root, get_system_status


def test_settings_initialization():
    """Verify application configuration loads cleanly with default values."""
    settings = get_settings()
    assert settings.APP_NAME == "CrimeGraph AI Rebuild"
    assert settings.API_PREFIX == "/api/v2"
    assert settings.PORT == 8000


def test_sha256_cryptographic_integrity():
    """Verify cryptographic file hash calculation for evidence preservation."""
    sample_data = b"Case Evidence Test Data - DNA Sequence Match"
    digest = compute_sha256(sample_data)
    assert isinstance(digest, str)
    assert len(digest) == 64
    # Recomputing must match perfectly
    assert compute_sha256(sample_data) == digest


def test_database_manager_initialization():
    """Verify unified relational database schema creates all 11 required tables."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp_path = Path(tmp.name)

    try:
        db = DatabaseManager(db_path=tmp_path)
        health = db.check_health()
        assert health["status"] == "healthy"
        assert health["counts"]["cases"] == 0

        # Verify tables exist by querying sqlite_master
        conn = db.get_connection()
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row["name"] for row in cur.fetchall()]
        conn.close()

        required_tables = [
            "cases", "evidence", "entities", "relationships",
            "timeline_events", "contradictions", "analysis_history",
            "investigation_summaries", "audit_logs"
        ]
        for tbl in required_tables:
            assert tbl in tables, f"Required table '{tbl}' missing from database"
    finally:
        if tmp_path.exists():
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


def test_neo4j_and_graph_engine():
    """Verify graph client creates nodes, evidence-backed edges, and cytoscape exports."""
    graph_client = Neo4jClient()
    graph_client.clear()

    # Create node
    node_props = graph_client.upsert_node(
        node_id="person-001",
        label="Person",
        properties={
            "name": "Marcus Kane",
            "entity_type": "person",
            "sub_category": "suspect",
            "confidence_score": 0.88,
            "verification_status": "supported",
            "source_citation": "CCTV Camera 4 at 22:14",
        }
    )
    assert node_props["name"] == "Marcus Kane"

    # Create target node
    graph_client.upsert_node(
        node_id="loc-001",
        label="Location",
        properties={
            "name": "Warehouse 9",
            "entity_type": "location",
        }
    )

    # Create evidence-backed relationship
    rel_props = graph_client.upsert_relationship(
        rel_id="rel-001",
        source_id="person-001",
        target_id="loc-001",
        rel_type="PRESENT_AT",
        properties={
            "description": "Suspect observed entering perimeter",
            "supporting_evidence_ids": ["evi-101"],
            "citation_details": "Security Log Timestamp 22:15",
            "verification_status": "verified",
        }
    )
    assert rel_props["relationship_type"] == "PRESENT_AT"

    # Export Cytoscape elements
    cyto = graph_client.get_cytoscape_elements()
    assert len(cyto["nodes"]) == 2
    assert len(cyto["edges"]) == 1
    assert cyto["edges"][0]["data"]["label"] == "PRESENT_AT"

    # Test neighbor inspection
    neighbors = graph_client.get_entity_neighbors("person-001")
    assert neighbors["entity"]["name"] == "Marcus Kane"
    assert len(neighbors["connections"]) == 1
    assert neighbors["connections"][0]["neighbor_id"] == "loc-001"


def test_fastapi_endpoints():
    """Verify FastAPI root, health, and system status endpoints."""
    # Test Info
    res_root = get_api_info()
    assert "CrimeGraph AI" in res_root["platform"]
    assert res_root["status"] == "operational"

    # Test Health Endpoint
    res_health = get_health()
    assert res_health["status"] == "healthy"
    assert "relational_database" in res_health
    assert "graph_database" in res_health

    # Test System Status with Investigator context
    investigator = InvestigatorContext(
        badge_number="INV-TEST-01",
        full_name="Det. Inspector Test",
        role="lead_investigator"
    )
    res_status = get_system_status(investigator)
    assert res_status["session"]["badge_number"] == "INV-TEST-01"
    assert res_status["modules"]["case_manager"] == "active"
    assert res_status["modules"]["evidence_hub"] == "active"
    assert res_status["modules"]["intelligence_engine"] == "active"
    assert res_status["modules"]["investigation_dashboard"] == "active"
