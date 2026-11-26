"""
Base Evidence Processor for CrimeGraph AI.

All evidence category processors implement this contract.
Every processor returns structured evidence findings, extracted timeline events,
suggested graph nodes/edges, and explicit scientific limitations.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class ProcessedEvidenceResult(BaseModel):
    """Normalized structured output from any evidence processor."""

    processor_name: str
    evidence_type: str
    status: str = "completed"
    is_fully_implemented: bool = True
    summary: str
    extracted_entities: List[Dict[str, Any]] = Field(default_factory=list)
    extracted_events: List[Dict[str, Any]] = Field(default_factory=list)
    suggested_graph_edges: List[Dict[str, Any]] = Field(default_factory=list)
    scientific_limitations: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    guardrail_warnings: List[str] = Field(default_factory=list)


class BaseEvidenceProcessor(ABC):
    """Abstract base class for multimodal evidence processors."""

    def __init__(self, name: str, evidence_type: str):
        self.name = name
        self.evidence_type = evidence_type

    @abstractmethod
    def process(
        self,
        raw_content: str | bytes | Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProcessedEvidenceResult:
        """Process evidence data and extract structured investigation intelligence."""
        pass
