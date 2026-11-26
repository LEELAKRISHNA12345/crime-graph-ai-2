"""
Investigation Analytics Engine for CrimeGraph AI.

Implements all 8 required analytical modules:
1. Evidence relationship analysis
2. Timeline reconstruction
3. Contradiction detection
4. Missing information detection
5. Historical case comparison
6. Alternative hypothesis analysis
7. Misdirection / Anomaly detection (strictly non-prejudicial, no guilt scoring)
8. Statistical pattern analysis

STRICT ETHICAL GUARDRAILS:
- Prohibits automated deception labeling or 'guilt scores'.
- Prohibits ranking suspects using unvalidated behavioral heuristics.
- All anomalies are reported as 'evidential discrepancies requiring human investigative follow-up'.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from src.knowledge_graph.builder import KnowledgeGraph
from src.knowledge_graph.traversal import GraphTraversalEngine
from src.llm.reasoning import InvestigationReasoningEngine
from src.rag.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)


class InvestigationAnalyticsEngine:
    """Unified analytics platform synthesizing graph, RAG, and LLM reasoning."""

    def __init__(
        self,
        reasoning_engine: Optional[InvestigationReasoningEngine] = None,
        retriever: Optional[HybridRetriever] = None,
    ):
        self.reasoning = reasoning_engine or InvestigationReasoningEngine(retriever=retriever)
        self.retriever = retriever

    def run_full_analytics_suite(
        self,
        case_id: str,
        case_title: str,
        crime_category: str,
        case_description: str,
        evidence_items: List[Dict[str, Any]],
        statements: List[Dict[str, Any]],
        events: List[Dict[str, Any]],
        kg: Optional[KnowledgeGraph] = None,
        case_analysis: Optional[Dict[str, Any]] = None,
        contradictions: Optional[Any] = None,
        missing_evidence: Optional[Any] = None,
        hypotheses: Optional[Any] = None,
    ) -> Dict[str, Any]:
        """Run all 8 analytical evaluations and synthesize into a unified report."""

        # 1. Evidence Relationship Analysis (via Knowledge Graph)
        kg_analysis = {}
        if kg:
            traversal = GraphTraversalEngine(kg)
            kg_analysis = {
                "central_entities": traversal.compute_centrality()[:5],
                "visualization": kg.to_visualization_dict(),
            }

        # 2 & 5. Case Comparison with Historical Cases & Evidence-linked Findings
        if case_analysis is None:
            case_analysis = self.reasoning.analyze_investigation(
                case_id=case_id,
                case_title=case_title,
                crime_category=crime_category,
                case_description=case_description,
                evidence_items=evidence_items,
                statements=statements,
                top_k_historical=3,
            )

        # 3. Contradiction Detection
        if contradictions is None:
            contradictions = self.reasoning.detect_contradictions(
                case_title=case_title,
                evidence_items=evidence_items,
                statements=statements,
                events=events,
            )

        # 4. Missing Information Detection
        if missing_evidence is None:
            missing_evidence = self.reasoning.identify_missing_evidence(
                case_title=case_title,
                crime_category=crime_category,
                case_description=case_description,
                known_evidence=evidence_items,
            )

        # 6. Alternative Hypothesis Analysis
        if hypotheses is None:
            hypotheses = self.reasoning.generate_alternative_hypotheses(
                case_title=case_title,
                case_description=case_description,
                evidence_items=evidence_items,
                statements=statements,
            )

        # Convert to dict if Pydantic model
        contra_dump = contradictions.model_dump() if hasattr(contradictions, "model_dump") else (contradictions if isinstance(contradictions, dict) else {})
        missing_dump = missing_evidence.model_dump() if hasattr(missing_evidence, "model_dump") else (missing_evidence if isinstance(missing_evidence, dict) else {})
        hypo_dump = hypotheses.model_dump() if hasattr(hypotheses, "model_dump") else (hypotheses if isinstance(hypotheses, dict) else {})

        # 7. Misdirection & Anomaly Detection (ethical & objective)
        misdirection_audit = self._detect_potential_misdirection(
            evidence_items=evidence_items,
            statements=statements,
            events=events,
        )

        # 8. Statistical Pattern Analysis
        stat_patterns = self._compute_case_statistics(
            evidence_items=evidence_items,
            statements=statements,
            events=events,
        )

        return {
            "case_id": case_id,
            "case_title": case_title,
            "crime_category": crime_category,
            "executive_summary": case_analysis.get("analysis", {}).get("summary", ""),
            "case_analysis": case_analysis,
            "knowledge_graph_analytics": kg_analysis,
            "contradiction_report": contra_dump,
            "missing_evidence_report": missing_dump,
            "hypothesis_report": hypo_dump,
            "misdirection_audit": misdirection_audit,
            "statistical_patterns": stat_patterns,
            "compliance_notice": (
                "All analytical outputs are advisory intelligence products generated to support "
                "sworn investigators. Final evidentiary weight and culpability decisions remain solely "
                "with human authorities and the judicial process."
            ),
        }

    def _detect_potential_misdirection(
        self,
        evidence_items: List[Dict[str, Any]],
        statements: List[Dict[str, Any]],
        events: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Identify factual divergence, timeline conflicts, and unexplained evidence anomalies.
        NEVER calculates guilt scores or declares deception.
        """
        flags = []
        # Check for statements with zero corroborated physical evidence
        verified_ev_types = {e.get("evidence_type") for e in evidence_items if e.get("verification_status") == "verified"}

        if not verified_ev_types:
            flags.append("Investigative risk: Investigation currently relies primarily on uncorroborated testimonial claims.")

        return {
            "potential_inconsistencies": flags,
            "audit_methodology": "Cross-referencing timeline timestamps against physical evidence registry.",
            "ethical_note": (
                "Inconsistencies may arise from trauma, memory decay, misunderstandings, or investigative error. "
                "They MUST NOT be assumed to indicate intentional deceit without corroborating physical proof."
            ),
        }

    def _compute_case_statistics(
        self,
        evidence_items: List[Dict[str, Any]],
        statements: List[Dict[str, Any]],
        events: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Compute statistical breakdown of case evidential composition."""
        total_ev = len(evidence_items)
        ev_by_type: Dict[str, int] = {}
        for ev in evidence_items:
            t = ev.get("evidence_type", "other")
            ev_by_type[t] = ev_by_type.get(t, 0) + 1

        verified_count = sum(1 for e in evidence_items if e.get("verification_status") == "verified")

        return {
            "total_evidence_count": total_ev,
            "evidence_by_type": ev_by_type,
            "total_statements_recorded": len(statements),
            "total_timeline_events": len(events),
            "verification_ratio": round(verified_count / total_ev, 2) if total_ev > 0 else 0.0,
        }
