"""
Investigation Reasoning Engine for CrimeGraph AI.

Orchestrates LLM inference with hybrid RAG retrieval, applying strict
investigative guardrails, source attribution, and Pydantic validation.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from src.llm.adapter import BaseLLMAdapter, get_llm_adapter
from src.llm.prompts import (
    CASE_COMPARISON_PROMPT_TEMPLATE,
    CONTRADICTION_DETECTION_PROMPT_TEMPLATE,
    INVESTIGATION_SYSTEM_INSTRUCTION,
)
from src.rag.hybrid_retriever import HybridRetriever, RetrievedCase
from src.schemas.analysis import (
    AnalysisResult,
    ContradictionReport,
    HypothesisReport,
    InvestigationFinding,
    MissingEvidenceReport,
    Timeline,
)

logger = logging.getLogger(__name__)


class InvestigationReasoningEngine:
    """Core intelligence engine orchestrating evidence reasoning and RAG analysis."""

    def __init__(
        self,
        llm_adapter: Optional[BaseLLMAdapter] = None,
        retriever: Optional[HybridRetriever] = None,
    ):
        self.llm = llm_adapter or get_llm_adapter()
        self.retriever = retriever

    def analyze_investigation(
        self,
        case_id: str,
        case_title: str,
        crime_category: str,
        case_description: str,
        evidence_items: List[Dict[str, Any]],
        statements: List[Dict[str, Any]],
        top_k_historical: int = 3,
    ) -> Dict[str, Any]:
        """
        Perform a comprehensive multi-perspective investigation analysis:
        1. Hybrid RAG retrieval of historical cases
        2. Evidence synthesis & finding generation (with supporting/counter evidence)
        3. Contradiction audit
        4. Hypothesis generation
        5. Missing evidence gap identification
        """
        # Format active case context
        evidence_summary = "\n".join(
            f"- [{e.get('evidence_type', 'evidence').upper()}] {e.get('title')}: {e.get('description')} "
            f"(Status: {e.get('verification_status', 'unverified')})"
            for e in evidence_items
        ) or "No formal physical or documentary evidence registered yet."

        statements_summary = "\n".join(
            f"- [STATEMENT: {s.get('person_name', 'Witness')}] {s.get('summary', s.get('content', ''))} "
            f"(Status: {s.get('verification_status', 'unverified')})"
            for s in statements
        ) or "No statements recorded."

        # 1. Retrieve Historical Cases via Hybrid RAG
        retrieved_cases: List[RetrievedCase] = []
        retrieved_context_text = "No historical cases available in repository."
        if self.retriever:
            rag_query = f"{crime_category}: {case_title}. {case_description}"
            retrieved_cases = self.retriever.retrieve(
                query=rag_query,
                top_k=top_k_historical,
            )
            if retrieved_cases:
                parts = []
                for idx, rc in enumerate(retrieved_cases, start=1):
                    parts.append(
                        f"--- Historical Case {idx}: {rc.case_number} - {rc.title} ({rc.crime_category}) ---\n"
                        f"Relevance: {rc.relevance_justification}\n"
                        f"Summary: {rc.content[:400]}...\n"
                        f"Notice: {rc.warning}"
                    )
                retrieved_context_text = "\n\n".join(parts)

        # 2. Case Analysis & Structured Findings
        prompt = CASE_COMPARISON_PROMPT_TEMPLATE.format(
            case_title=case_title,
            crime_category=crime_category,
            case_description=case_description,
            evidence_summary=evidence_summary,
            statements_summary=statements_summary,
            retrieved_cases_context=retrieved_context_text,
        )

        analysis_result = self.llm.generate_structured(
            prompt=prompt,
            response_model=AnalysisResult,
            system_instruction=INVESTIGATION_SYSTEM_INSTRUCTION,
        )

        return {
            "case_id": case_id,
            "case_title": case_title,
            "retrieved_historical_cases": [rc.to_dict() for rc in retrieved_cases],
            "analysis": analysis_result.model_dump(),
        }

    def detect_contradictions(
        self,
        case_title: str,
        evidence_items: List[Dict[str, Any]],
        statements: List[Dict[str, Any]],
        events: List[Dict[str, Any]],
    ) -> ContradictionReport:
        """Identify conflicting testimonies, physical impossibilities, and inconsistencies."""
        evidence_text = "\n".join(
            f"- [{e.get('evidence_type', 'item')}] {e.get('title')}: {e.get('description')}"
            for e in evidence_items
        ) or "None"

        statements_text = "\n".join(
            f"- [{s.get('person_name', 'Subject')}] {s.get('content')}"
            for s in statements
        ) or "None"

        events_text = "\n".join(
            f"- [{ev.get('event_time', 'time unknown')}] {ev.get('description')} (Loc: {ev.get('location', 'N/A')})"
            for ev in events
        ) or "None"

        prompt = CONTRADICTION_DETECTION_PROMPT_TEMPLATE.format(
            case_title=case_title,
            evidence_context=evidence_text,
            statements_context=statements_text,
            timeline_context=events_text,
        )

        return self.llm.generate_structured(
            prompt=prompt,
            response_model=ContradictionReport,
            system_instruction=INVESTIGATION_SYSTEM_INSTRUCTION,
        )

    def identify_missing_evidence(
        self,
        case_title: str,
        crime_category: str,
        case_description: str,
        known_evidence: List[Dict[str, Any]],
    ) -> MissingEvidenceReport:
        """Audit investigation completeness and recommend critical investigative steps."""
        evidence_summary = "\n".join(
            f"- {e.get('title')} ({e.get('evidence_type')})" for e in known_evidence
        ) or "No physical evidence"

        prompt = (
            f"Review this {crime_category} investigation: '{case_title}'.\n"
            f"Description: {case_description}\n\n"
            f"Currently Collected Evidence:\n{evidence_summary}\n\n"
            f"Identify critical missing investigative evidence or unperformed forensic actions "
            f"that standard investigative protocol requires (e.g., ballistics comparison, alibi verification, "
            f"cell tower dumps, financial audits, security camera canvas)."
        )

        return self.llm.generate_structured(
            prompt=prompt,
            response_model=MissingEvidenceReport,
            system_instruction=INVESTIGATION_SYSTEM_INSTRUCTION,
        )

    def generate_alternative_hypotheses(
        self,
        case_title: str,
        case_description: str,
        evidence_items: List[Dict[str, Any]],
        statements: List[Dict[str, Any]],
    ) -> HypothesisReport:
        """Formulate multiple competing testable investigative hypotheses to prevent tunnel vision."""
        ev_text = "\n".join(f"- {e.get('title')}: {e.get('description')}" for e in evidence_items)
        st_text = "\n".join(f"- {s.get('person_name')}: {s.get('content')}" for s in statements)

        prompt = (
            f"Case: {case_title}\n"
            f"Description: {case_description}\n\n"
            f"Evidence:\n{ev_text}\n\n"
            f"Statements:\n{st_text}\n\n"
            f"Formulate competing, scientifically grounded investigative hypotheses. "
            f"For each hypothesis, cite supporting evidence, counter-evidence, and concrete tests "
            f"that detectives can execute to confirm or falsify it."
        )

        return self.llm.generate_structured(
            prompt=prompt,
            response_model=HypothesisReport,
            system_instruction=INVESTIGATION_SYSTEM_INSTRUCTION,
        )
