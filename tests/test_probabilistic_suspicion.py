"""
Unit and Integration Tests for Probabilistic Suspicion & Statistical Person Assessment Engine.
"""

import pytest
from src.analytics.probabilistic_suspicion import (
    ProbabilisticSuspicionEngine,
    DocumentSuspicionReport,
    get_suspicion_engine,
)


@pytest.fixture
def suspicion_engine():
    return ProbabilisticSuspicionEngine()


def test_01_closed_world_extraction_and_bayesian_calculation(suspicion_engine):
    """Verify that suspicion engine strictly extracts from file text and computes Bayesian probabilities."""
    text = (
        "Investigation of Midtown Gallery Robbery. "
        "Arthur Henderson observed a dark utility van parked near the service alley. "
        "Marcus Vance entered the facility without authorization and severed the alarm wires with hydraulic cutters. "
        "Julian Thorne assisted Vance by driving the getaway vehicle away from the scene without headlights. "
        "Detective Sarah Jenkins arrived at 02:45 and secured the crime scene."
    )

    report = suspicion_engine.analyze_document_text(text=text, file_name="Midtown_Robbery_Report.txt")

    assert isinstance(report, DocumentSuspicionReport)
    assert report.total_persons_detected >= 3
    assert "STRICT CLOSED-WORLD CONSTRAINT" in report.closed_world_audit

    names = [p.name for p in report.persons]
    assert any("Marcus Vance" in n for n in names)
    assert any("Arthur Henderson" in n for n in names)

    # Vance should have critical/high suspicion due to unauthorized entry & wire cutting
    vance = next(p for p in report.persons if "Marcus Vance" in p.name)
    assert vance.posterior_probability >= 0.70
    assert vance.bayes_factor > 1.0
    assert len(vance.incriminating_mentions) >= 1
    assert "🔴" in vance.suspicion_tier

    # Henderson should have low suspicion (witness/observer)
    henderson = next(p for p in report.persons if "Arthur Henderson" in p.name)
    assert henderson.posterior_probability < 0.40

    # Verify statistical metrics
    for p in report.persons:
        assert 0.0 <= p.posterior_probability <= 1.0
        assert 0.0 <= p.confidence_interval_95[0] <= p.posterior_probability <= p.confidence_interval_95[1] <= 1.0
        assert p.standard_error >= 0.0


def test_02_real_legal_case_mehra_suspicion_graph(suspicion_engine):
    """Test with real Supreme Court case: K.N. Mehra v. State of Rajasthan."""
    mehra_facts = (
        "K. N. Mehra was a flight cadet at Jodhpur Flying Club. "
        "M. Z. Phillips was a discharged cadet. "
        "On May 14, 1952, Mehra took Harvard aircraft HT-822 without authorization. "
        "Phillips accompanied Mehra in the dual-control cockpit without consent. "
        "They crossed the Pakistan border without permission and landed at Marir near Karachi. "
        "Station Commander Flight Lieutenant confirmed neither cadet had consent to operate Harvard HT-822."
    )

    report = suspicion_engine.analyze_document_text(text=mehra_facts, file_name="Mehra_v_Rajasthan.txt")

    assert report.total_persons_detected >= 2
    mehra = next((p for p in report.persons if "Mehra" in p.name), None)
    phillips = next((p for p in report.persons if "Phillips" in p.name), None)

    assert mehra is not None
    assert phillips is not None

    # Both cadets should have high suspicion probability due to unauthorized cross-border taking
    assert mehra.posterior_probability >= 0.75
    assert phillips.posterior_probability >= 0.60

    # Check graph construction
    graph = report.graph_data
    assert len(graph["nodes"]) >= 3
    assert len(graph["edges"]) >= 2
    assert any(n["id"] == "doc_root" for n in graph["nodes"])


def test_03_graph_data_and_node_sizing(suspicion_engine):
    """Verify Vis.js graph nodes are properly sized proportional to suspicion probability."""
    text = (
        "Alice Smith stole the diamonds without permission. "
        "Bob Jones was a bystander who reported the theft."
    )
    report = suspicion_engine.analyze_document_text(text=text, file_name="Case_Docket.txt")
    graph = report.graph_data

    alice_node = next(n for n in graph["nodes"] if "Alice" in n["label"])
    bob_node = next(n for n in graph["nodes"] if "Bob" in n["label"])

    # Alice has higher suspicion, so her node size must be larger than Bob's
    assert alice_node["size"] > bob_node["size"]
    assert "incriminating" in [e.get("label") for e in graph["edges"]]


def test_04_singleton_engine():
    """Verify singleton accessor."""
    e1 = get_suspicion_engine()
    e2 = get_suspicion_engine()
    assert e1 is e2
    assert isinstance(e1, ProbabilisticSuspicionEngine)
