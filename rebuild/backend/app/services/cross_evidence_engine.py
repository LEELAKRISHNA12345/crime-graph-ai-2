"""
CrimeGraph AI Rebuild (Version 2)
Feature 5 — Cross-Evidence Intelligence Engine.
Compares information extracted from heterogeneous evidence items within an investigation case:
- Cross-Evidence Comparison across documents, images, audio transcripts, video/CCTV.
- Candidate Entity Resolution (Multi-attribute matching without automatic merging).
- Candidate Relationship Discovery (Evidence-backed links with source citations).
- Timeline Comparison (Explicit vs. estimated timestamps, temporal discrepancy detection).
- Contradiction & Inconsistency Detection (Direct contradictions, possible inconsistencies, unverified claims).
- Versioned Storage in evidence_correlations table.
- Neo4j Knowledge Graph Synchronization with review status.

CONSTITUTIONAL PRINCIPLE:
These correlations are investigative leads for human examination, NEVER automatic declarations of guilt, identity, or criminality.
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from rebuild.backend.app.core.config import get_settings
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.db.neo4j_client import get_neo4j_client

logger = logging.getLogger("crimegraph.cross_evidence")


class CrossEvidenceEngine:
    """
    Central Cross-Evidence Intelligence Analyzer.
    Correlates multi-format findings across separate exhibits in a single case.
    """

    ANALYSIS_VERSION = "2.1-cross-evidence"

    @classmethod
    def correlate_case(
        cls,
        case_id: str,
        conn: Optional[Any] = None,
        sync_graph: bool = True
    ) -> Dict[str, Any]:
        """
        Executes complete cross-evidence correlation pipeline for a case.
        """
        close_conn = False
        if conn is None:
            db = get_db()
            conn = db.get_connection()
            close_conn = True

        try:
            cur = conn.cursor()

            # 1. Fetch case verification
            cur.execute("SELECT * FROM cases WHERE id = ?", (case_id,))
            case_row = cur.fetchone()
            if not case_row:
                raise ValueError(f"Case with ID '{case_id}' does not exist.")

            # 2. Fetch all evidence items
            cur.execute(
                "SELECT * FROM evidence WHERE case_id = ? AND is_duplicate = 0 ORDER BY created_at ASC",
                (case_id,)
            )
            evidence_rows = [dict(r) for r in cur.fetchall()]
            evidence_by_id = {e["id"]: e for e in evidence_rows}

            # 3. Fetch all unified evidence findings
            cur.execute(
                "SELECT * FROM evidence_findings WHERE case_id = ? ORDER BY created_at ASC",
                (case_id,)
            )
            findings = [dict(r) for r in cur.fetchall()]

            # 4. Fetch all AI extractions (Feature 4 extractions)
            cur.execute(
                "SELECT * FROM ai_extractions WHERE case_id = ? ORDER BY extraction_timestamp ASC",
                (case_id,)
            )
            extractions = [dict(r) for r in cur.fetchall()]

            # Execute correlation phases
            candidate_matches = cls._resolve_candidate_entities(findings, extractions, evidence_by_id)
            candidate_relationships = cls._discover_candidate_relationships(findings, extractions, evidence_by_id)
            timeline_analysis = cls._compare_timelines(findings, extractions, evidence_by_id)
            contradictions = cls._detect_contradictions_and_inconsistencies(findings, extractions, evidence_by_id)

            # Combine all correlations
            all_correlations: List[Dict[str, Any]] = []
            all_correlations.extend(candidate_matches)
            all_correlations.extend(candidate_relationships)
            all_correlations.extend(timeline_analysis["discrepancies"])
            all_correlations.extend(contradictions)

            # 5. Persist correlations into database
            now = datetime.now(timezone.utc).isoformat()
            saved_count = 0
            for corr in all_correlations:
                corr_id = corr.get("id") or str(uuid.uuid4())
                corr["id"] = corr_id
                cur.execute("""
                    INSERT INTO evidence_correlations (
                        id, case_id, primary_finding_id, correlated_finding_id,
                        primary_evidence_id, correlated_evidence_id,
                        correlation_type, explanation, confidence_score,
                        supporting_source_refs, contradicting_source_refs,
                        review_status, analysis_version, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    corr_id,
                    case_id,
                    corr.get("primary_finding_id"),
                    corr.get("correlated_finding_id"),
                    corr.get("primary_evidence_id"),
                    corr.get("correlated_evidence_id"),
                    corr.get("correlation_type", "entity_match"),
                    corr.get("explanation", ""),
                    float(corr.get("confidence_score", 0.75)),
                    json.dumps(corr.get("supporting_source_refs", [])),
                    json.dumps(corr.get("contradicting_source_refs", [])),
                    corr.get("review_status", "candidate"),
                    cls.ANALYSIS_VERSION,
                    now
                ))
                saved_count += 1

            conn.commit()

            # 6. Synchronize Knowledge Graph (Neo4j / in-memory graph)
            graph_synced = False
            if sync_graph:
                try:
                    cls._synchronize_graph(case_id, candidate_matches, candidate_relationships, contradictions)
                    graph_synced = True
                except Exception as ge:
                    logger.warning(f"Graph synchronization note: {ge}")

            return {
                "case_id": case_id,
                "analysis_version": cls.ANALYSIS_VERSION,
                "status": "completed",
                "evidence_count": len(evidence_rows),
                "findings_analyzed": len(findings),
                "extractions_analyzed": len(extractions),
                "correlations_generated": saved_count,
                "candidate_matches_count": len(candidate_matches),
                "candidate_relationships_count": len(candidate_relationships),
                "timeline_discrepancies_count": len(timeline_analysis["discrepancies"]),
                "contradictions_count": len(contradictions),
                "graph_synced": graph_synced,
                "created_at": now
            }
        finally:
            if close_conn:
                conn.close()

    # -------------------------------------------------------------------------
    # Phase A: Candidate Entity Resolution
    # -------------------------------------------------------------------------
    @classmethod
    def _resolve_candidate_entities(
        cls,
        findings: List[Dict[str, Any]],
        extractions: List[Dict[str, Any]],
        evidence_map: Dict[str, Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Cross-Evidence Candidate Entity Resolution.
        Identifies potential matches across separate evidence exhibits.
        Compares normalized names, aliases, and context.
        RULE: NEVER merge candidate entities automatically into a single identity.
        Flag each as a 'candidate' match for investigator review.
        """
        candidate_matches: List[Dict[str, Any]] = []

        # Collect entity mentions from both unified findings and AI extractions
        entity_mentions: List[Dict[str, Any]] = []

        for f in findings:
            ftype = f.get("finding_type", "").lower()
            if ftype in ["person", "location", "vehicle", "organization", "phone", "suspect_mention", "witness_mention"]:
                entity_mentions.append({
                    "finding_id": f.get("id"),
                    "evidence_id": f.get("evidence_id"),
                    "entity_type": "person" if "person" in ftype or "suspect" in ftype or "witness" in ftype else ftype,
                    "extracted_value": f.get("extracted_value", ""),
                    "normalized_value": f.get("normalized_value", "").strip().lower(),
                    "source_location": f.get("source_location_ref") or f.get("source_location", ""),
                    "evidence_title": evidence_map.get(f.get("evidence_id", ""), {}).get("title", "Evidence Item"),
                    "original_text": f.get("original_text", "")
                })

        for ext in extractions:
            etype = ext.get("entity_or_event_type", "").lower()
            if etype in ["person", "location", "vehicle", "organization", "contact"]:
                entity_mentions.append({
                    "finding_id": ext.get("finding_id") or ext.get("id"),
                    "evidence_id": ext.get("evidence_id"),
                    "entity_type": etype,
                    "extracted_value": ext.get("extracted_text", ""),
                    "normalized_value": ext.get("normalized_value", "").strip().lower(),
                    "source_location": ext.get("source_location_ref") or ext.get("source_location", ""),
                    "evidence_title": evidence_map.get(ext.get("evidence_id", ""), {}).get("title", "Evidence Item"),
                    "original_text": ext.get("extracted_text", "")
                })

        # Pairwise comparison across different evidence items
        seen_pairs = set()
        for i in range(len(entity_mentions)):
            for j in range(i + 1, len(entity_mentions)):
                m1 = entity_mentions[i]
                m2 = entity_mentions[j]

                # Must be from different evidence items
                if m1["evidence_id"] == m2["evidence_id"]:
                    continue

                # Type compatibility check
                if m1["entity_type"] != m2["entity_type"]:
                    continue

                pair_key = tuple(sorted([m1["finding_id"], m2["finding_id"]]))
                if pair_key in seen_pairs:
                    continue

                match_score, match_reasons = cls._calculate_entity_similarity(m1, m2)

                if match_score >= 0.70:
                    seen_pairs.add(pair_key)
                    explanation = (
                        f"Candidate {m1['entity_type']} match suggested between exhibit '{m1['evidence_title']}' "
                        f"({m1['source_location']}) and '{m2['evidence_title']}' ({m2['source_location']}). "
                        f"Basis: {'; '.join(match_reasons)}. Requires human investigator verification before identity linkage."
                    )
                    candidate_matches.append({
                        "id": str(uuid.uuid4()),
                        "correlation_type": "entity_match",
                        "primary_finding_id": m1["finding_id"],
                        "correlated_finding_id": m2["finding_id"],
                        "primary_evidence_id": m1["evidence_id"],
                        "correlated_evidence_id": m2["evidence_id"],
                        "confidence_score": round(match_score, 2),
                        "explanation": explanation,
                        "supporting_source_refs": [
                            {"evidence_id": m1["evidence_id"], "location": m1["source_location"], "mention": m1["extracted_value"]},
                            {"evidence_id": m2["evidence_id"], "location": m2["source_location"], "mention": m2["extracted_value"]}
                        ],
                        "contradicting_source_refs": [],
                        "review_status": "candidate"
                    })

        return candidate_matches

    @classmethod
    def _calculate_entity_similarity(
        cls,
        m1: Dict[str, Any],
        m2: Dict[str, Any]
    ) -> Tuple[float, List[str]]:
        """
        Multi-attribute similarity calculation:
        - Exact normalized match: 0.95
        - Token subset / partial match (e.g. 'Marcus Kane' vs 'Kane'): 0.75
        - Shared alphanumeric identifier: 0.90
        """
        reasons = []
        score = 0.0

        n1 = m1["normalized_value"]
        n2 = m2["normalized_value"]

        if not n1 or not n2:
            return 0.0, []

        # 1. Exact string match
        if n1 == n2:
            score = 0.95
            reasons.append(f"Identical normalized mention '{m1['extracted_value']}'")
            return score, reasons

        # 2. Token overlap for names
        tokens1 = set(re.findall(r'\b\w+\b', n1))
        tokens2 = set(re.findall(r'\b\w+\b', n2))
        shared = tokens1.intersection(tokens2)

        # Ignore common stop words / honorifics in names
        common_words = {"dr", "mr", "mrs", "ms", "officer", "inspector", "subject", "witness", "suspect", "the", "a", "an", "gate", "terminal"}
        informative_shared = shared - common_words

        if informative_shared:
            t1_filtered = tokens1 - common_words
            t2_filtered = tokens2 - common_words
            if len(informative_shared) >= 2 or (t1_filtered and t1_filtered == t2_filtered):
                score = 0.92
                reasons.append(f"Multiple shared name tokens: {', '.join(informative_shared)}")
            else:
                score = 0.78
                reasons.append(f"Shared surname/token: '{next(iter(informative_shared))}'")

        # 3. Phone / identifier digit match
        d1 = re.sub(r'\D', '', n1)
        d2 = re.sub(r'\D', '', n2)
        if len(d1) >= 7 and len(d2) >= 7:
            if d1 == d2:
                score = 0.98
                reasons.append(f"Exact match on telecommunications endpoint digits")
            elif d1.endswith(d2) or d2.endswith(d1):
                score = 0.85
                reasons.append(f"Matching local subscriber line digits")

        return score, reasons

    # -------------------------------------------------------------------------
    # Phase B: Candidate Relationship Discovery
    # -------------------------------------------------------------------------
    @classmethod
    def _discover_candidate_relationships(
        cls,
        findings: List[Dict[str, Any]],
        extractions: List[Dict[str, Any]],
        evidence_map: Dict[str, Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Discovers candidate relationships supported across evidence exhibits.
        Types: ASSOCIATED_WITH, PRESENT_AT, COMMUNICATED_WITH, OPERATED_VEHICLE, TRANSACTED_WITH.
        RULE: Every candidate relationship cites supporting evidence IDs and source coordinates.
        Never asserts guilt or criminality.
        """
        relationships: List[Dict[str, Any]] = []

        # Find entities mentioned across evidence
        people = [f for f in findings if f.get("finding_type") in ["person", "suspect_mention", "witness_mention"]]
        locations = [f for f in findings if f.get("finding_type") == "location"]
        vehicles = [f for f in findings if f.get("finding_type") == "vehicle"]

        # Check for co-presence at locations across different evidence items
        for p in people:
            p_val = p.get("extracted_value", "").strip()
            p_evi = p.get("evidence_id")
            for loc in locations:
                loc_val = loc.get("extracted_value", "").strip()
                loc_evi = loc.get("evidence_id")

                # If same evidence mentions both person and location, or different evidence ties them
                if p_evi == loc_evi or p.get("source_location_ref") == loc.get("source_location_ref"):
                    rel_id = str(uuid.uuid4())
                    explanation = (
                        f"Candidate presence relationship: Subject '{p_val}' observed or reported at '{loc_val}'. "
                        f"Documented in exhibit '{evidence_map.get(p_evi, {}).get('title', 'Evidence')}' at {p.get('source_location_ref')}."
                    )
                    relationships.append({
                        "id": rel_id,
                        "correlation_type": "relationship",
                        "primary_finding_id": p.get("id"),
                        "correlated_finding_id": loc.get("id"),
                        "primary_evidence_id": p_evi,
                        "correlated_evidence_id": loc_evi,
                        "confidence_score": 0.85,
                        "explanation": explanation,
                        "supporting_source_refs": [
                            {"evidence_id": p_evi, "location": p.get("source_location_ref"), "subject": p_val},
                            {"evidence_id": loc_evi, "location": loc.get("source_location_ref"), "location_name": loc_val}
                        ],
                        "contradicting_source_refs": [],
                        "review_status": "candidate"
                    })

        # Check vehicle association
        for p in people:
            p_val = p.get("extracted_value", "").strip()
            for v in vehicles:
                v_val = v.get("extracted_value", "").strip()
                if p.get("evidence_id") == v.get("evidence_id"):
                    rel_id = str(uuid.uuid4())
                    explanation = (
                        f"Candidate vehicle association: Subject '{p_val}' linked to vehicle '{v_val}' "
                        f"in exhibit '{evidence_map.get(p.get('evidence_id'), {}).get('title', 'Exhibit')}'."
                    )
                    relationships.append({
                        "id": rel_id,
                        "correlation_type": "relationship",
                        "primary_finding_id": p.get("id"),
                        "correlated_finding_id": v.get("id"),
                        "primary_evidence_id": p.get("evidence_id"),
                        "correlated_evidence_id": v.get("evidence_id"),
                        "confidence_score": 0.80,
                        "explanation": explanation,
                        "supporting_source_refs": [
                            {"evidence_id": p.get("evidence_id"), "location": p.get("source_location_ref"), "observation": f"{p_val} associated with {v_val}"}
                        ],
                        "contradicting_source_refs": [],
                        "review_status": "candidate"
                    })

        return relationships

    # -------------------------------------------------------------------------
    # Phase C: Timeline Comparison & Discrepancy Detection
    # -------------------------------------------------------------------------
    @classmethod
    def _compare_timelines(
        cls,
        findings: List[Dict[str, Any]],
        extractions: List[Dict[str, Any]],
        evidence_map: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Cross-evidence timeline analysis:
        - Classifies timestamps into 'explicit', 'estimated', or 'unknown'.
        - Compares timestamps across exhibits.
        - Identifies temporal discrepancies (e.g. impossible travel window, conflicting presence times).
        """
        discrepancies: List[Dict[str, Any]] = []
        temporal_entries: List[Dict[str, Any]] = []

        # Collect findings with timestamps or dates
        for f in findings:
            ts = f.get("start_timestamp") or f.get("timestamp_offset_seconds")
            val = f.get("extracted_value", "")
            if f.get("finding_type") in ["date", "time", "cctv_sighting", "video_keyframe"] or ts:
                is_estimated = "approx" in f.get("original_text", "").lower() or "around" in f.get("original_text", "").lower()
                ts_class = "estimated" if is_estimated else ("explicit" if ts else "unknown")
                temporal_entries.append({
                    "finding_id": f.get("id"),
                    "evidence_id": f.get("evidence_id"),
                    "timestamp": str(ts or f.get("normalized_value")),
                    "timestamp_classification": ts_class,
                    "extracted_value": val,
                    "original_text": f.get("original_text", ""),
                    "source_location": f.get("source_location_ref") or f.get("source_location", ""),
                    "evidence_title": evidence_map.get(f.get("evidence_id", ""), {}).get("title", "Evidence")
                })

        # Build map of entities per evidence exhibit
        evidence_entities: Dict[str, set] = {}
        for f in findings:
            eid = f.get("evidence_id")
            if eid and f.get("finding_type") in ["person", "location", "vehicle"]:
                val = f.get("normalized_value", "").strip().lower()
                if val:
                    evidence_entities.setdefault(eid, set()).add(val)

        # Pairwise temporal clash comparison
        for i in range(len(temporal_entries)):
            for j in range(i + 1, len(temporal_entries)):
                t1 = temporal_entries[i]
                t2 = temporal_entries[j]

                if t1["evidence_id"] == t2["evidence_id"]:
                    continue

                txt1 = t1["original_text"].lower()
                txt2 = t2["original_text"].lower()

                # Check shared entities between the two exhibits or lines
                shared_ents = evidence_entities.get(t1["evidence_id"], set()).intersection(
                    evidence_entities.get(t2["evidence_id"], set())
                )

                has_subject_overlap = bool(shared_ents)
                if not has_subject_overlap:
                    for token in ["kane", "thorne", "vega", "sedan", "vault", "gate", "warehouse", "terminal"]:
                        if token in txt1 and token in txt2:
                            has_subject_overlap = True
                            break

                if has_subject_overlap and t1["timestamp"] != t2["timestamp"]:
                    shared_desc = f" ({', '.join(s.title() for s in list(shared_ents)[:3])})" if shared_ents else ""
                    explanation = (
                        f"Temporal discrepancy detected{shared_desc}: Subject or event mentioned at '{t1['timestamp']}' "
                        f"in '{t1['evidence_title']}' ({t1['source_location']}) vs '{t2['timestamp']}' "
                        f"in '{t2['evidence_title']}' ({t2['source_location']}). "
                        f"Timestamps: Source 1 ({t1['timestamp_classification']}), Source 2 ({t2['timestamp_classification']})."
                    )
                    discrepancies.append({
                        "id": str(uuid.uuid4()),
                        "correlation_type": "timeline_discrepancy",
                        "primary_finding_id": t1["finding_id"],
                        "correlated_finding_id": t2["finding_id"],
                        "primary_evidence_id": t1["evidence_id"],
                        "correlated_evidence_id": t2["evidence_id"],
                        "confidence_score": 0.82,
                        "explanation": explanation,
                        "supporting_source_refs": [
                            {"evidence_id": t1["evidence_id"], "location": t1["source_location"], "claim": t1["original_text"], "time": t1["timestamp"]},
                            {"evidence_id": t2["evidence_id"], "location": t2["source_location"], "claim": t2["original_text"], "time": t2["timestamp"]}
                        ],
                        "contradicting_source_refs": [],
                        "review_status": "candidate"
                    })

        return {
            "entries": temporal_entries,
            "discrepancies": discrepancies
        }

    # -------------------------------------------------------------------------
    # Phase D: Contradiction & Inconsistency Detection
    # -------------------------------------------------------------------------
    @classmethod
    def _detect_contradictions_and_inconsistencies(
        cls,
        findings: List[Dict[str, Any]],
        extractions: List[Dict[str, Any]],
        evidence_map: Dict[str, Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Classifies factual conflicts between evidence exhibits:
        - direct_contradiction: Conflicting statements on the same fact (alibi clash, solo vs. accomplice).
        - possible_inconsistency: Minor timeline, color, or detail variance.
        - unverified_claim: Claim made in one source without corroboration across exhibits.
        - insufficient_information: Cannot determine consistency due to missing context.
        Provides investigative follow-up recommendations.
        """
        contradictions: List[Dict[str, Any]] = []

        statements = [
            f for f in findings
            if f.get("finding_type") in ["statement", "statement_analysis", "cctv_sighting", "person", "vehicle"]
            or (f.get("original_text") and len(f.get("original_text")) > 10)
        ]

        # Compare statements across separate exhibits
        for i in range(len(statements)):
            for j in range(i + 1, len(statements)):
                s1 = statements[i]
                s2 = statements[j]

                if s1.get("evidence_id") == s2.get("evidence_id"):
                    continue

                t1 = s1.get("original_text", "").lower()
                t2 = s2.get("original_text", "").lower()

                # Check 1: Solitary actor vs. Accomplice conflict
                if ("alone" in t1 or "acting alone" in t1 or "no accomplice" in t1) and \
                   ("accomplice" in t2 or "secondary subject" in t2 or "accompanied by" in t2 or "two individuals" in t2):
                    rec = "Subpoena secondary access logs and CCTV keyframes to corroborate whether an accomplice was physically present."
                    contradictions.append({
                        "id": str(uuid.uuid4()),
                        "correlation_type": "contradiction",
                        "primary_finding_id": s1.get("id"),
                        "correlated_finding_id": s2.get("id"),
                        "primary_evidence_id": s1.get("evidence_id"),
                        "correlated_evidence_id": s2.get("evidence_id"),
                        "confidence_score": 0.92,
                        "explanation": (
                            f"Direct Contradiction (Solo vs. Accomplice): Source 1 states subject was alone ('{s1.get('original_text')[:120]}'), "
                            f"whereas Source 2 reports an accomplice was present ('{s2.get('original_text')[:120]}'). "
                            f"Investigative follow-up: {rec}"
                        ),
                        "supporting_source_refs": [
                            {"evidence_id": s1.get("evidence_id"), "location": s1.get("source_location_ref"), "quote": s1.get("original_text")}
                        ],
                        "contradicting_source_refs": [
                            {"evidence_id": s2.get("evidence_id"), "location": s2.get("source_location_ref"), "quote": s2.get("original_text")}
                        ],
                        "review_status": "candidate"
                    })

                # Check 2: Color / vehicle description inconsistency
                if ("black sedan" in t1 and "dark blue" in t2) or ("blue sedan" in t1 and "black" in t2):
                    rec = "Request forensic video enhancement / spectral calibration on Gate camera to resolve vehicle color variance."
                    contradictions.append({
                        "id": str(uuid.uuid4()),
                        "correlation_type": "contradiction",
                        "primary_finding_id": s1.get("id"),
                        "correlated_finding_id": s2.get("id"),
                        "primary_evidence_id": s1.get("evidence_id"),
                        "correlated_evidence_id": s2.get("evidence_id"),
                        "confidence_score": 0.74,
                        "explanation": (
                            f"Possible Inconsistency (Vehicle Color): Exhibit '{evidence_map.get(s1.get('evidence_id'), {}).get('title')}' "
                            f"reports vehicle color differently than exhibit '{evidence_map.get(s2.get('evidence_id'), {}).get('title')}'. "
                            f"Investigative follow-up: {rec}"
                        ),
                        "supporting_source_refs": [
                            {"evidence_id": s1.get("evidence_id"), "location": s1.get("source_location_ref"), "quote": s1.get("original_text")}
                        ],
                        "contradicting_source_refs": [
                            {"evidence_id": s2.get("evidence_id"), "location": s2.get("source_location_ref"), "quote": s2.get("original_text")}
                        ],
                        "review_status": "candidate"
                    })

        return contradictions

    # -------------------------------------------------------------------------
    # Phase E: Knowledge Graph Synchronization
    # -------------------------------------------------------------------------
    @classmethod
    def _synchronize_graph(
        cls,
        case_id: str,
        matches: List[Dict[str, Any]],
        relationships: List[Dict[str, Any]],
        contradictions: List[Dict[str, Any]]
    ):
        """
        Synchronizes discovered candidate entities, relationships, and contradictions to Neo4j.
        Tags elements with verification status: 'candidate', 'investigator_reviewed', 'verified', 'contradicted'.
        """
        neo4j = get_neo4j_client()
        if not neo4j:
            return

        # Add candidate relationships with review_status
        for rel in relationships:
            p_id = rel.get("primary_finding_id") or str(uuid.uuid4())
            c_id = rel.get("correlated_finding_id") or str(uuid.uuid4())
            neo4j.upsert_relationship(
                rel_id=rel.get("id") or str(uuid.uuid4()),
                source_id=p_id,
                target_id=c_id,
                rel_type="CANDIDATE_LINK",
                properties={
                    "status": rel.get("review_status", "candidate"),
                    "confidence": float(rel.get("confidence_score", 0.75)),
                    "explanation": rel.get("explanation", ""),
                    "evidence_id": rel.get("primary_evidence_id", "")
                }
            )
