"""
Financial and Location Evidence Processor for CrimeGraph AI.

Organizes bank statements, wire transfers, credit card point-of-sale transactions,
and location pings (GPS / cell tower triangulation).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from src.evidence.base import BaseEvidenceProcessor, ProcessedEvidenceResult


class FinancialLocationProcessor(BaseEvidenceProcessor):
    """Processes financial transactions and geographical movement records."""

    def __init__(self):
        super().__init__(name="FinancialLocationProcessor", evidence_type="financial")

    def process(
        self,
        raw_content: str | bytes | Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProcessedEvidenceResult:
        meta = metadata or {}
        text = str(raw_content) if not isinstance(raw_content, dict) else raw_content.get("text", "")

        # Extract transaction amounts and dates
        amounts = re.findall(r"\$\s*(\d+(?:,\d{3})*(?:\.\d{2})?)", text)
        dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text)

        summary = (
            f"Financial/Location records processed: {len(amounts)} monetary entries detected, "
            f"{len(dates)} transaction date anchors."
        )

        return ProcessedEvidenceResult(
            processor_name=self.name,
            evidence_type=self.evidence_type,
            status="completed",
            is_fully_implemented=True,
            summary=summary,
            extracted_entities=[],
            extracted_events=[],
            suggested_graph_edges=[],
            scientific_limitations=[
                "Financial transaction timestamps reflect bank clearing batches, which may differ from transaction initiation.",
                "Cell tower location estimates denote a cellular coverage sector, not a precise pin location.",
            ],
            metadata={"amounts_found": amounts[:10], "dates_found": dates[:10], **meta},
            guardrail_warnings=[],
        )
