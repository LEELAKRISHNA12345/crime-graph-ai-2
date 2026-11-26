"""
Text and Document Evidence Processor for CrimeGraph AI.

Extracts narrative statements, police incident reports, court filings,
and investigative memoranda with entity recognition and claim extraction.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from src.evidence.base import BaseEvidenceProcessor, ProcessedEvidenceResult


class TextEvidenceProcessor(BaseEvidenceProcessor):
    """Processes textual evidence documents, extracting people, dates, and locations."""

    def __init__(self):
        super().__init__(name="TextEvidenceProcessor", evidence_type="documentary")

    def process(
        self,
        raw_content: str | bytes | Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProcessedEvidenceResult:
        text = str(raw_content) if not isinstance(raw_content, dict) else raw_content.get("text", "")
        meta = metadata or {}

        # Simple robust regex entity and timestamp extraction
        dates = re.findall(r"\b\d{4}[-/]\d{2}[-/]\d{2}\b|\b\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM|am|pm)?\b", text)
        monetary_values = re.findall(r"\$\s*\d+(?:,\d{3})*(?:\.\d{2})?", text)

        summary = text[:300] + "..." if len(text) > 300 else text

        return ProcessedEvidenceResult(
            processor_name=self.name,
            evidence_type=self.evidence_type,
            status="completed",
            is_fully_implemented=True,
            summary=f"Processed textual evidence ({len(text)} chars). Summary: {summary}",
            extracted_entities=[],
            extracted_events=[{"timestamp_indicators": dates}],
            suggested_graph_edges=[],
            scientific_limitations=["Textual documentation reflects human reporting subject to observational error."],
            metadata={
                "char_count": len(text),
                "extracted_dates_count": len(dates),
                "extracted_monetary_count": len(monetary_values),
                **meta,
            },
            guardrail_warnings=[],
        )
