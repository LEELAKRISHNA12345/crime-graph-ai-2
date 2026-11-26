"""
Pydantic v2 models for **investigation findings** and the
consolidated **investigation report**.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.analysis import (
    AnalysisResult,
    ContradictionReport,
    EvidenceReference,
    HypothesisReport,
    MissingEvidenceReport,
    SourceReference,
    Timeline,
)


# ── Enumerations ──────────────────────────────────────────────────────────


class FindingType(str, Enum):
    """Kind of investigative finding."""

    OBSERVATION = "observation"
    CONCLUSION = "conclusion"
    HYPOTHESIS = "hypothesis"
    RECOMMENDATION = "recommendation"
    CONTRADICTION = "contradiction"
    GAP = "gap"


class FindingSourceType(str, Enum):
    """Origin of the finding."""

    HUMAN = "human"
    AI = "ai"
    HYBRID = "hybrid"


# ═══════════════════════════════════════════════════════════════════════════
# Finding CRUD
# ═══════════════════════════════════════════════════════════════════════════


class FindingCreate(BaseModel):
    """Payload for creating an investigation finding."""

    model_config = ConfigDict(use_enum_values=True)

    case_id: UUID
    finding_type: FindingType
    title: str = Field(..., min_length=1, max_length=512)
    description: str = Field(..., min_length=1)
    supporting_evidence: list[EvidenceReference] = Field(default_factory=list)
    contradicting_evidence: list[EvidenceReference] = Field(default_factory=list)
    confidence: float = Field(0.5, ge=0.0, le=1.0)
    uncertainty_description: Optional[str] = None
    alternative_explanations: list[str] = Field(default_factory=list)
    further_verification_required: Optional[str] = None
    source_type: FindingSourceType = Field(FindingSourceType.AI)
    created_by: Optional[str] = None


class FindingInDB(BaseModel):
    """Finding record as stored in the database."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: UUID
    case_id: UUID
    finding_type: FindingType
    title: str
    description: str
    supporting_evidence: list[Any] = Field(default_factory=list)
    contradicting_evidence: list[Any] = Field(default_factory=list)
    confidence: Optional[float] = None
    uncertainty_description: Optional[str] = None
    alternative_explanations: list[Any] = Field(default_factory=list)
    further_verification_required: Optional[str] = None
    source_type: FindingSourceType
    created_by: Optional[str] = None
    created_at: datetime


# ═══════════════════════════════════════════════════════════════════════════
# Knowledge-graph summary (embedded in report)
# ═══════════════════════════════════════════════════════════════════════════


class GraphSummary(BaseModel):
    """High-level statistics about the case knowledge graph."""

    total_nodes: int = 0
    total_edges: int = 0
    entity_type_counts: dict[str, int] = Field(default_factory=dict)
    relationship_type_counts: dict[str, int] = Field(default_factory=dict)
    central_entities: list[str] = Field(
        default_factory=list,
        description="Top entities by connectivity.",
    )


# ═══════════════════════════════════════════════════════════════════════════
# Full investigation report
# ═══════════════════════════════════════════════════════════════════════════


class InvestigationReport(BaseModel):
    """
    Consolidated investigation report for a single case.

    Aggregates every analytic dimension — findings, timeline,
    contradictions, hypotheses, evidence gaps, and graph metrics —
    into one deliverable document model.
    """

    case_id: UUID
    case_summary: str = Field(..., description="Narrative summary of the case.")
    findings: list[FindingInDB] = Field(default_factory=list)
    analysis_results: list[AnalysisResult] = Field(default_factory=list)
    timeline: Optional[Timeline] = None
    contradictions: Optional[ContradictionReport] = None
    hypotheses: Optional[HypothesisReport] = None
    missing_evidence: Optional[MissingEvidenceReport] = None
    knowledge_graph_summary: Optional[GraphSummary] = None
    sources: list[SourceReference] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    model_info: Optional[str] = None
