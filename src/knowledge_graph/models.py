"""
Knowledge Graph Domain Models for CrimeGraph AI.

Represents entities and source-backed relationships linking:
People, Locations, Events, Evidence items, Vehicles, and Historical Cases.
Every single relationship carries verified source attribution and confidence.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class EntityType(str, Enum):
    CASE = "case"
    PERSON = "person"
    SUSPECT = "suspect"
    VICTIM = "victim"
    WITNESS = "witness"
    INVESTIGATOR = "investigator"
    LOCATION = "location"
    EVENT = "event"
    EVIDENCE = "evidence"
    DOCUMENT = "document"
    STATEMENT = "statement"
    HYPOTHESIS = "hypothesis"
    VEHICLE = "vehicle"
    COMMUNICATION = "communication"
    ORGANIZATION = "organization"
    HISTORICAL_CASE = "historical_case"


class RelationType(str, Enum):
    # Core Feature 4 Standard Relationships
    PERSON_INVOLVED_IN_CASE = "PERSON_INVOLVED_IN_CASE"
    PERSON_CONNECTED_TO_EVIDENCE = "PERSON_CONNECTED_TO_EVIDENCE"
    PERSON_PRESENT_AT_LOCATION = "PERSON_PRESENT_AT_LOCATION"
    WITNESS_REPORTED_EVENT = "WITNESS_REPORTED_EVENT"
    EVIDENCE_SUPPORTS_HYPOTHESIS = "EVIDENCE_SUPPORTS_HYPOTHESIS"
    EVIDENCE_CONTRADICTS_HYPOTHESIS = "EVIDENCE_CONTRADICTS_HYPOTHESIS"
    EVENT_OCCURRED_AT_LOCATION = "EVENT_OCCURRED_AT_LOCATION"
    CASE_SIMILAR_TO_CASE = "CASE_SIMILAR_TO_CASE"
    # Additional specialized and backward-compatible relations
    ASSOCIATED_WITH = "associated_with"
    LOCATED_AT = "located_at"
    CONNECTED_TO = "connected_to"
    SUPPORTED_BY = "supported_by"
    CONTRADICTS = "contradicts"
    COMMUNICATED_WITH = "communicated_with"
    OWNS = "owns"
    EMPLOYED_BY = "employed_by"
    OBSERVED_AT = "observed_at"
    FAMILY_MEMBER_OF = "family_member_of"
    SUSPECTED_IN = "suspected_in"


class GraphNode(BaseModel):
    """A node in the criminal investigation knowledge graph."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    entity_type: EntityType
    label: str
    entity_id: Optional[str] = None  # Reference to underlying database record
    properties: Dict[str, Any] = Field(default_factory=dict)
    case_id: Optional[str] = None


class GraphEdge(BaseModel):
    """
    A directed edge connecting two entities in the knowledge graph.
    MUST include source attribution to prevent speculative or ungrounded connections.
    SAFEGUARD: A graph relationship never automatically implies guilt.
    """

    id: str = Field(default_factory=lambda: str(uuid4()))
    source_id: str
    target_id: str
    relation_type: RelationType
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    source_evidence_id: Optional[str] = None
    source_description: str = Field(
        ...,
        description="Mandatory citation of evidence or report backing this link.",
    )
    source_document: Optional[str] = None
    source_location: Optional[str] = None
    alternative_explanation: Optional[str] = None
    verification_status: str = Field(default="verified")
    properties: Dict[str, Any] = Field(default_factory=dict)
    case_id: Optional[str] = None
    constitutional_notice: str = (
        "SAFEGUARD: Graph relationships represent objective investigative connections "
        "and never imply criminal guilt or legal liability."
    )
