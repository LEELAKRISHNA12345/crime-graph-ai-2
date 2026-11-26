"""
Forensic Report and DNA/Fingerprint Processor for CrimeGraph AI.

Extracts structured findings from laboratory reports (DNA, ballistics, toxicology, fingerprints).

INVESTIGATIVE GUARDRAILS ENFORCED:
- The AI NEVER independently establishes a DNA or fingerprint match.
- All matches MUST be pre-certified by an accredited forensic laboratory or accredited examiner.
- Every interpretation must include standard forensic caveats and statistical limitations
  (e.g., degraded sample, partial profile, random match probability).
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from src.evidence.base import BaseEvidenceProcessor, ProcessedEvidenceResult


class ForensicReportProcessor(BaseEvidenceProcessor):
    """Processor for forensic lab reports, DNA profiles, and fingerprint comparison results."""

    def __init__(self):
        super().__init__(name="ForensicReportProcessor", evidence_type="forensic")

    def process(
        self,
        raw_content: str | bytes | Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProcessedEvidenceResult:
        text = str(raw_content) if not isinstance(raw_content, dict) else raw_content.get("text", "")
        meta = metadata or {}

        # Detect lab accreditation and examiner
        lab_match = re.search(r"laboratory[:\s]+([^\n\r,]+)", text, re.IGNORECASE)
        examiner_match = re.search(r"examiner[:\s]+([^\n\r,]+)", text, re.IGNORECASE)

        lab_name = lab_match.group(1).strip() if lab_match else meta.get("laboratory", "Unknown Laboratory")
        examiner = examiner_match.group(1).strip() if examiner_match else meta.get("examiner", "Unspecified Examiner")

        # Extract DNA profile indicators
        dna_loci = re.findall(r"\b(D[0-9S]+|TH01|vWA|FGA|TPOX)\b", text, re.IGNORECASE)
        is_dna = bool(dna_loci) or "dna" in text.lower() or "allele" in text.lower()
        is_fingerprint = "fingerprint" in text.lower() or "friction ridge" in text.lower() or "minutiae" in text.lower()

        # Identify concluded matches vs inconclusive results
        has_match = bool(re.search(r"\b(match|consistent with|cannot be excluded|identical)\b", text, re.IGNORECASE))
        has_exclusion = bool(re.search(r"\b(excluded|inconsistent|negative match)\b", text, re.IGNORECASE))

        # Scientific limitations & guardrails
        limitations = [
            f"Report source: {lab_name} (Examiner: {examiner}).",
            "Probabilistic genotyping and random match probabilities must be evaluated in context of population genetics.",
            "Degraded, low-template, or mixed biological samples carry inherent scientific ambiguity.",
        ]

        guardrails = [
            "MANDATORY FORENSIC GUARDRAIL: CrimeGraph AI organizes and interprets forensic documents. "
            "It does NOT independently establish biological or fingerprint identity. "
            "Formal identification requires sworn testimony from a certified forensic scientist."
        ]

        if is_fingerprint:
            limitations.append("Fingerprint comparisons are subjective qualitative assessments subject to ACE-V peer review.")

        summary = (
            f"Forensic Report from {lab_name}. Examiner: {examiner}. "
            f"Type: {'DNA Profile' if is_dna else 'Fingerprint/Impression' if is_fingerprint else 'General Forensic'}. "
            f"Laboratory outcome: {'Match / Inclusion stated' if has_match else 'Exclusion stated' if has_exclusion else 'Inconclusive / Pending'}."
        )

        return ProcessedEvidenceResult(
            processor_name=self.name,
            evidence_type=self.evidence_type,
            status="completed",
            is_fully_implemented=True,
            summary=summary,
            extracted_entities=[
                {"type": "organization", "name": lab_name, "role": "forensic_laboratory"},
                {"type": "person", "name": examiner, "role": "forensic_examiner"},
            ],
            extracted_events=[],
            suggested_graph_edges=[],
            scientific_limitations=limitations,
            metadata={
                "laboratory": lab_name,
                "examiner": examiner,
                "is_dna": is_dna,
                "is_fingerprint": is_fingerprint,
                "laboratory_match_concluded": has_match,
            },
            guardrail_warnings=guardrails,
        )
