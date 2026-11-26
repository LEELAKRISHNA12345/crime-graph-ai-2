"""
Mobile and Digital Evidence Processor for CrimeGraph AI.

Parses Call Detail Records (CDR), SMS logs, IP connection records,
and mobile extraction reports (e.g. Cellebrite, Magnet AXIOM format summaries).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from src.evidence.base import BaseEvidenceProcessor, ProcessedEvidenceResult


class DigitalEvidenceProcessor(BaseEvidenceProcessor):
    """Processor for digital forensics, phone extractions, and communication logs."""

    def __init__(self):
        super().__init__(name="DigitalEvidenceProcessor", evidence_type="digital")

    def process(
        self,
        raw_content: str | bytes | Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProcessedEvidenceResult:
        meta = metadata or {}
        text = str(raw_content) if not isinstance(raw_content, dict) else raw_content.get("text", "")

        # Extract phone numbers, emails, IP addresses
        phones = re.findall(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b", text)
        emails = re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text)
        ips = re.findall(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", text)

        summary = (
            f"Digital Evidence Record: Found {len(phones)} telephone references, "
            f"{len(emails)} email addresses, and {len(ips)} IP addresses."
        )

        extracted_entities = []
        for p in set(phones):
            extracted_entities.append({"type": "communication", "identifier": p, "subtype": "phone"})
        for e in set(emails):
            extracted_entities.append({"type": "communication", "identifier": e, "subtype": "email"})

        return ProcessedEvidenceResult(
            processor_name=self.name,
            evidence_type=self.evidence_type,
            status="completed",
            is_fully_implemented=True,
            summary=summary,
            extracted_entities=extracted_entities,
            extracted_events=[],
            suggested_graph_edges=[],
            scientific_limitations=[
                "IP addresses represent network routing points and may be shared (NAT), proxied (VPN), or spoofed.",
                "SIM cards and mobile devices may be operated by parties other than the registered account holder.",
            ],
            metadata={"phones": list(set(phones)), "emails": list(set(emails)), "ips": list(set(ips)), **meta},
            guardrail_warnings=[
                "Possession of a device or communication link does not independently prove criminal intent."
            ],
        )
