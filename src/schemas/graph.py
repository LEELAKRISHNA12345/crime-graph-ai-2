"""
Pydantic v2 models for the **knowledge graph** layer.

Covers nodes, edges, and a combined data transfer object used to
feed graph visualisations (e.g. Pyvis, Streamlit).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.evidence import VerificationStatus


# ═══════════════════════════════════════════════════════════════════════════
# Graph Node
# ═══════════════════════════════════════════════════════════════════════════


class GraphNodeBase(BaseModel):
    """Fields common to every graph node model."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    entity_type: str = Field(
        ...,
        max_length=128,
        description="Semantic type, e.g. 'person', 'evidence', 'location'.",
    )
    entity_id: UUID = Field(
        ..., description="Primary key of the underlying domain entity."
    )
    label: str = Field(
        ..., max_length=512, description="Human-readable display label."
    )
    properties: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary key-value metadata for the node.",
    )
    case_id: Optional[UUID] = Field(
        None, description="Optional scoping to a single case."
    )


class GraphNodeCreate(GraphNodeBase):
    """Payload for creating a new graph node."""
    pass


class GraphNodeInDB(GraphNodeBase):
    """Graph node as persisted in the database."""

    id: UUID
    created_at: datetime


# ═══════════════════════════════════════════════════════════════════════════
# Graph Edge
# ═══════════════════════════════════════════════════════════════════════════


class GraphEdgeBase(BaseModel):
    """Fields common to every graph edge model."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    source_node_id: UUID
    target_node_id: UUID
    relationship_type: str = Field(
        ...,
        max_length=256,
        description="Semantic label for the edge, e.g. 'WITNESSED', 'FOUND_AT'.",
    )
    description: Optional[str] = None
    confidence: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="Edge confidence (0-1)."
    )
    source_evidence_id: Optional[UUID] = Field(
        None, description="Evidence that supports this relationship."
    )
    source_description: Optional[str] = None
    verification_status: VerificationStatus = Field(VerificationStatus.UNKNOWN)
    properties: dict[str, Any] = Field(default_factory=dict)
    case_id: Optional[UUID] = None


class GraphEdgeCreate(GraphEdgeBase):
    """Payload for creating a new graph edge."""
    pass


class GraphEdgeInDB(GraphEdgeBase):
    """Graph edge as persisted in the database."""

    id: UUID
    created_at: datetime


# ═══════════════════════════════════════════════════════════════════════════
# Combined graph payload (for visualisation)
# ═══════════════════════════════════════════════════════════════════════════


class GraphData(BaseModel):
    """
    Complete graph snapshot: nodes + edges.

    Suitable for serialisation to the front-end or to Pyvis.
    """

    nodes: list[GraphNodeInDB] = Field(default_factory=list)
    edges: list[GraphEdgeInDB] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Extra info such as filters applied or case_id scope.",
    )
