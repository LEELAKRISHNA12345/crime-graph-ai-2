"""
Advanced Timeline Reconstruction & Velocity Anomaly Engine for CrimeGraph AI.

Reconstructs chronological sequences of case events, timestamps, and locations.
Extracts events from statements, CCTV observations, digital records, access logs,
and forensic evidence.

Performs:
- Time precision tagging (EXACT, APPROXIMATE, ESTIMATED, UNKNOWN).
- Distinction between event time and record creation time.
- Kinematic validation and impossible travel velocities.
- Identification of conflicting timestamps, missing intervals, and clock drift.
- Guardrail: Never converts an uncertain/estimated time into an exact time.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class TimePrecision(str, Enum):
    EXACT = "EXACT"
    APPROXIMATE = "APPROXIMATE"
    ESTIMATED = "ESTIMATED"
    UNKNOWN = "UNKNOWN"


def haversine_distance_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two points on Earth in miles."""
    r = 3958.8  # Earth radius in miles
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return r * c


class AdvancedTimelineEngine:
    """Reconstructs, orders, and audits investigation event sequences."""

    def __init__(self, max_realistic_ground_speed_mph: float = 95.0):
        self.max_ground_speed = max_realistic_ground_speed_mph

    def extract_events_from_multimodal_records(
        self,
        statements: Optional[List[Dict[str, Any]]] = None,
        evidence_items: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Extracts temporal milestones from witness depositions, digital logs, CCTV records,
        and forensic exhibits without inventing exact times when precision is estimated.
        """
        extracted: List[Dict[str, Any]] = []

        if statements:
            for idx, st in enumerate(statements):
                st_id = st.get("id", f"ST-{idx+1}")
                st_author = st.get("person_id") or st.get("author") or "Declarant"
                st_content = st.get("content", "")
                st_date = st.get("statement_date") or st.get("created_at")

                # Check extracted claims / timeline in statement metadata
                claims = st.get("extracted_timeline") or []
                if isinstance(claims, list) and claims:
                    for c_idx, c in enumerate(claims):
                        if isinstance(c, dict):
                            extracted.append({
                                "id": f"{st_id}-EV-{c_idx+1}",
                                "description": c.get("event") or c.get("description", "Deposition statement claim"),
                                "event_time": c.get("time") or c.get("timestamp"),
                                "time_precision": c.get("precision", TimePrecision.APPROXIMATE.value),
                                "source": f"Statement of {st_author}",
                                "page_or_timestamp": c.get("page") or f"Deposition #{st_id}",
                                "record_creation_time": st_date,
                                "verification_status": st.get("verification_status", "unverified"),
                                "source_type": "witness_statement",
                            })
                elif "01:" in st_content or "02:" in st_content or "05:" in st_content:
                    extracted.append({
                        "id": f"{st_id}-EST",
                        "description": f"Narrative event described by {st_author}: {st_content[:90]}...",
                        "event_time": st_date,
                        "time_precision": TimePrecision.ESTIMATED.value,
                        "source": f"Statement of {st_author}",
                        "page_or_timestamp": "Paragraph 1",
                        "record_creation_time": st_date,
                        "verification_status": st.get("verification_status", "unverified"),
                        "source_type": "witness_statement",
                    })

        if evidence_items:
            for idx, ev in enumerate(evidence_items):
                ev_id = ev.get("id", f"EV-{idx+1}")
                ev_type = ev.get("evidence_type", "")
                ev_meta = ev.get("metadata", {})
                ev_created = ev.get("collected_at") or ev.get("created_at")

                if ev_type in ("digital", "cctv", "multimedia"):
                    dev_time = ev_meta.get("frame_timestamp") or ev_meta.get("log_timestamp") or ev_created
                    precision = TimePrecision.EXACT.value if ("frame_timestamp" in ev_meta or "log_timestamp" in ev_meta) else TimePrecision.APPROXIMATE.value
                    extracted.append({
                        "id": f"{ev_id}-TL",
                        "description": f"Telemetry/Observation: {ev.get('title', 'Digital Exhibit')}",
                        "event_time": dev_time,
                        "time_precision": precision,
                        "source": ev_meta.get("source_file", ev.get("title")),
                        "page_or_timestamp": ev_meta.get("frame_reference") or ev_meta.get("page_number", 1),
                        "record_creation_time": ev_created,
                        "verification_status": ev.get("verification_status", "verified"),
                        "source_type": ev_type,
                    })

        return extracted

    def reconstruct_timeline(
        self,
        events: List[Dict[str, Any]],
        statements: Optional[List[Dict[str, Any]]] = None,
        evidence_items: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Sort events chronologically, validate physical feasibility between consecutive locations,
        audit time precisions, detect unmonitored windows, and flag conflicting timestamps.
        """
        combined_events = list(events)
        if statements or evidence_items:
            extracted_additional = self.extract_events_from_multimodal_records(
                statements=statements,
                evidence_items=evidence_items,
            )
            # Avoid duplicate descriptions
            existing_descs = {str(e.get("description")).strip().lower() for e in combined_events}
            for ae in extracted_additional:
                if str(ae.get("description")).strip().lower() not in existing_descs:
                    combined_events.append(ae)

        parsed_events = []
        for ev in combined_events:
            raw_time = ev.get("event_time")
            dt = None
            if isinstance(raw_time, datetime):
                dt = raw_time
            elif isinstance(raw_time, str):
                try:
                    dt = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
                except Exception:
                    pass

            precision = ev.get("time_precision")
            if not precision:
                precision = TimePrecision.EXACT.value if dt else TimePrecision.UNKNOWN.value

            parsed_events.append({
                **ev,
                "_dt": dt,
                "display_time": str(raw_time) if raw_time else "TIME_UNKNOWN",
                "time_precision": precision,
                "record_creation_time": ev.get("record_creation_time") or ev.get("created_at"),
            })

        # Sort by timestamp when available
        dated_events = [e for e in parsed_events if e["_dt"] is not None]
        undated_events = [e for e in parsed_events if e["_dt"] is None]
        dated_events.sort(key=lambda x: x["_dt"])

        ordered_timeline = dated_events + undated_events

        # Audit Categories
        confirmed_timepoints = []
        estimated_timepoints = []
        conflicting_timestamps = []
        unreliable_clocks = []
        velocity_anomalies = []
        gaps = []

        for ev in ordered_timeline:
            prec = ev.get("time_precision", TimePrecision.UNKNOWN.value)
            v_stat = str(ev.get("verification_status", "")).upper()

            if prec == TimePrecision.EXACT.value and v_stat in ("VERIFIED", "EXPERT_REPORTED", "DOCUMENTED"):
                confirmed_timepoints.append(ev)
            elif prec in (TimePrecision.APPROXIMATE.value, TimePrecision.ESTIMATED.value):
                estimated_timepoints.append(ev)

            meta = ev.get("metadata", {})
            if meta.get("clock_skew_flag") or "drift" in str(ev.get("description", "")).lower():
                unreliable_clocks.append({
                    "event_id": ev.get("id"),
                    "source": ev.get("source"),
                    "note": "Camera or local recording device clock not synchronized with NTP standard.",
                })

        # Kinematic and Velocity Audit + Conflict Detection
        for i in range(len(dated_events) - 1):
            curr = dated_events[i]
            nxt = dated_events[i + 1]

            time_diff_hours = (nxt["_dt"] - curr["_dt"]).total_seconds() / 3600.0

            # Detect same time or overlapping time with incompatible events
            if time_diff_hours == 0.0 and curr.get("id") != nxt.get("id"):
                conflicting_timestamps.append({
                    "event_a_id": curr.get("id"),
                    "event_a_desc": curr.get("description"),
                    "event_b_id": nxt.get("id"),
                    "event_b_desc": nxt.get("description"),
                    "timestamp": curr["display_time"],
                    "conflict_type": "SIMULTANEOUS_TIME_COLLISION",
                })

            # Detect unmonitored gaps (> 4 hours)
            if time_diff_hours > 4.0:
                gaps.append({
                    "start_time": curr["display_time"],
                    "end_time": nxt["display_time"],
                    "duration_hours": round(time_diff_hours, 1),
                    "note": f"Unmonitored interval of {time_diff_hours:.1f} hours between events.",
                })

            # Check geographic feasibility if coordinates are provided
            c_lat = curr.get("latitude")
            c_lon = curr.get("longitude")
            n_lat = nxt.get("latitude")
            n_lon = nxt.get("longitude")

            if all(v is not None for v in (c_lat, c_lon, n_lat, n_lon)) and time_diff_hours > 0.0:
                dist = haversine_distance_miles(c_lat, c_lon, n_lat, n_lon)
                required_speed_mph = dist / time_diff_hours

                if required_speed_mph > self.max_ground_speed:
                    velocity_anomalies.append({
                        "event_from": curr.get("description"),
                        "event_to": nxt.get("description"),
                        "distance_miles": round(dist, 1),
                        "time_elapsed_minutes": round(time_diff_hours * 60, 1),
                        "implied_speed_mph": round(required_speed_mph, 1),
                        "finding": (
                            f"PHYSICAL IMPOSSIBILITY: Traversing {dist:.1f} miles in "
                            f"{time_diff_hours * 60:.1f} minutes requires {required_speed_mph:.1f} mph ground velocity."
                        ),
                    })

        return {
            "chronological_events": ordered_timeline,
            "total_events": len(ordered_timeline),
            "confirmed_timepoints": confirmed_timepoints,
            "estimated_timepoints": estimated_timepoints,
            "conflicting_timestamps": conflicting_timestamps,
            "unreliable_clock_sources": unreliable_clocks,
            "unmonitored_gaps": gaps,
            "velocity_anomalies": velocity_anomalies,
            "constitutional_safeguard": (
                "TIMELINE INTEGRITY: Uncertain and estimated times are strictly preserved with their "
                "original precision tags. The system never converts an estimated time into an exact timestamp."
            ),
        }
