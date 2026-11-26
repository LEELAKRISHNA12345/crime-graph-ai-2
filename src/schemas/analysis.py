"""
Pydantic v2 models for **AI analysis structured output**.

These schemas define the expected shape of LLM responses so that
results can be validated, stored, and surfaced consistently.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ═══════════════════════════════════════════════════════════════════════════
# Source reference (shared building block)
# ═══════════════════════════════════════════════════════════════════════════


class SourceReference(BaseModel):
    """Pointer to the original material that supports a claim."""

    source_type: str = Field(
        ..., description="E.g. witness_statement, forensic_report, case_file."
    )
    source_description: str
    source_id: Optional[UUID] = None
    page_number: Optional[int] = None
    reliability_assessment: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════
# Evidence reference (used inside findings)
# ═══════════════════════════════════════════════════════════════════════════


class EvidenceReference(BaseModel):
    """Lightweight reference to a piece of evidence."""

    evidence_id: Optional[UUID] = None
    title: str
    description: str
    relevance: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════
# Investigation finding (single)
# ═══════════════════════════════════════════════════════════════════════════


class InvestigationFinding(BaseModel):
    """
    One discrete finding produced by AI analysis.

    Every finding carries its supporting and contradicting evidence,
    a confidence score, and an explicit uncertainty description to
    discourage over-reliance on probabilistic outputs.
    """

    model_config = ConfigDict(from_attributes=True)

    finding: str = Field(..., description="Concise statement of the finding.")
    supporting_evidence: list[EvidenceReference] = Field(
        default_factory=list,
        description="Evidence that supports this finding.",
    )
    contradicting_evidence: list[EvidenceReference] = Field(
        default_factory=list,
        description="Evidence that contradicts or weakens this finding.",
    )
    source_references: list[SourceReference] = Field(
        default_factory=list,
        description="Original sources underpinning the finding.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score (0 = no confidence, 1 = certain).",
    )
    uncertainty_description: Optional[str] = Field(
        None,
        description="Narrative explanation of what makes this uncertain.",
    )
    alternative_explanations: list[str] = Field(
        default_factory=list,
        description="Other plausible interpretations of the same evidence.",
    )
    further_verification_required: Optional[str] = Field(
        None,
        description="Steps that could confirm or disprove this finding.",
    )


# ═══════════════════════════════════════════════════════════════════════════
# Full analysis result
# ═══════════════════════════════════════════════════════════════════════════


class AnalysisResult(BaseModel):
    """
    Complete structured output from an AI analysis run.

    Wraps multiple findings with top-level metadata about the
    model, its limitations, and an executive summary.
    """

    findings: list[InvestigationFinding] = Field(default_factory=list)
    summary: str = Field(..., description="Executive summary of the analysis.")
    limitations: list[str] = Field(
        default_factory=list,
        description="Known limitations or caveats of this analysis.",
    )
    model_info: Optional[str] = Field(
        None,
        description="Model identifier and version used.",
    )


# ═══════════════════════════════════════════════════════════════════════════
# Timeline
# ═══════════════════════════════════════════════════════════════════════════


class TimelineEvent(BaseModel):
    """Single event on a reconstructed timeline."""

    event_time: Optional[datetime] = None
    time_precision: str = Field(
        "unknown",
        description="One of: exact, approximate, estimated, unknown.",
    )
    description: str
    location: Optional[str] = None
    persons_involved: list[str] = Field(default_factory=list)
    source_references: list[SourceReference] = Field(default_factory=list)
    confidence: float = Field(0.5, ge=0.0, le=1.0)


class Timeline(BaseModel):
    """Ordered sequence of events reconstructed from case data."""

    events: list[TimelineEvent] = Field(default_factory=list)
    gaps: list[str] = Field(
        default_factory=list,
        description="Identified gaps or missing periods in the timeline.",
    )
    notes: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════
# Contradiction report
# ═══════════════════════════════════════════════════════════════════════════


class Contradiction(BaseModel):
    """A single identified contradiction between sources."""

    claim_a: str
    source_a: str
    claim_b: str
    source_b: str
    significance: str = Field(
        ..., description="Why this contradiction matters to the investigation."
    )
    possible_resolution: Optional[str] = None
    confidence: float = Field(0.5, ge=0.0, le=1.0)


class ContradictionReport(BaseModel):
    """Collection of contradictions found during analysis."""

    contradictions: list[Contradiction] = Field(default_factory=list)
    summary: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════
# Hypothesis report
# ═══════════════════════════════════════════════════════════════════════════


class Hypothesis(BaseModel):
    """A single investigative hypothesis with supporting rationale."""

    hypothesis: str
    supporting_evidence: list[EvidenceReference] = Field(default_factory=list)
    contradicting_evidence: list[EvidenceReference] = Field(default_factory=list)
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    tests: list[str] = Field(
        default_factory=list,
        description="Actionable steps to test/confirm this hypothesis.",
    )


class HypothesisReport(BaseModel):
    """Set of competing hypotheses generated from case data."""

    hypotheses: list[Hypothesis] = Field(default_factory=list)
    recommended: Optional[str] = Field(
        None, description="Which hypothesis is most supported, if any."
    )
    summary: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════
# Missing evidence report
# ═══════════════════════════════════════════════════════════════════════════


class MissingEvidence(BaseModel):
    """A piece of evidence that is expected but absent."""

    description: str
    why_expected: str = Field(
        ..., description="Why this evidence would normally exist."
    )
    potential_sources: list[str] = Field(
        default_factory=list,
        description="Where this evidence might be obtained.",
    )
    impact_if_found: str = Field(
        ..., description="How finding this evidence would affect the case."
    )
    priority: str = Field(
        "medium", description="Retrieval priority: low / medium / high / critical."
    )


class MissingEvidenceReport(BaseModel):
    """Catalogue of evidence gaps identified during analysis."""

    missing_items: list[MissingEvidence] = Field(default_factory=list)
    summary: Optional[str] = None
