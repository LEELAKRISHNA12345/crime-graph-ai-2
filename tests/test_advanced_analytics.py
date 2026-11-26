"""
Unit Tests for Advanced Timeline Kinematics & ACH Competing Hypotheses.
"""

from datetime import datetime, timedelta
from src.analytics.timeline import AdvancedTimelineEngine, haversine_distance_miles
from src.analytics.hypotheses import CompetingHypothesesEngine


def test_haversine_distance():
    # New York City (40.7128, -74.0060) to Philadelphia (39.9526, -75.1652) ~ 80-85 miles
    dist = haversine_distance_miles(40.7128, -74.0060, 39.9526, -75.1652)
    assert 75.0 < dist < 95.0


def test_timeline_impossible_velocity_detection():
    engine = AdvancedTimelineEngine(max_realistic_ground_speed_mph=90.0)

    t0 = datetime(2026, 11, 4, 14, 0, 0)
    t1 = t0 + timedelta(minutes=15)  # 15 minutes later

    events = [
        {
            "event_time": t0.isoformat(),
            "description": "Suspect observed at Location A (New York)",
            "latitude": 40.7128,
            "longitude": -74.0060,
        },
        {
            "event_time": t1.isoformat(),
            "description": "Traffic camera ping at Location B (Philadelphia)",
            "latitude": 39.9526,
            "longitude": -75.1652,
        },
    ]

    result = engine.reconstruct_timeline(events)

    # 80+ miles in 15 minutes requires ~320+ mph, which exceeds ground speed
    assert len(result["velocity_anomalies"]) == 1
    anomaly = result["velocity_anomalies"][0]
    assert anomaly["implied_speed_mph"] > 300.0
    assert "PHYSICAL IMPOSSIBILITY" in anomaly["finding"]


def test_competing_hypotheses_ach_matrix():
    ach = CompetingHypothesesEngine()

    hypotheses = [
        {"id": "H1", "title": "Insider Theft with Keycard Access"},
        {"id": "H2", "title": "External Cyber Breach via Wireless Network"},
        {"id": "H3", "title": "Physical Safe Drilling via Basement Wall"},
    ]

    evidence_eval = [
        {
            "evidence_id": "E1",
            "description": "Electronic server room log records authorized keycard swipe at 02:14 AM",
            "ratings": {"H1": "consistent", "H2": "inconsistent", "H3": "inconsistent"},
        },
        {
            "evidence_id": "E2",
            "description": "Basement masonry wall shows zero drilling, vibration, or structural dust",
            "ratings": {"H1": "consistent", "H2": "consistent", "H3": "inconsistent"},
        },
    ]

    ach_result = ach.evaluate(hypotheses=hypotheses, evidence_evaluations=evidence_eval)

    assert len(ach_result.hypotheses_evaluated) == 3
    # H1 has 0 inconsistencies -> highest credibility score
    assert ach_result.most_credible_hypothesis == "Insider Theft with Keycard Access"
    # H3 has 2 inconsistencies -> heavily penalized
    h3_score = [h for h in ach_result.hypotheses_evaluated if h.hypothesis_id == "H3"][0]
    assert h3_score.inconsistency_count == 2
    assert h3_score.relative_credibility_score < 0.25
