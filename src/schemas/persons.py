"""
Pydantic v2 models for **persons**, **statements**, and case-person links.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.evidence import VerificationStatus


# ── Enumerations ──────────────────────────────────────────────────────────


class PersonType(str, Enum):
    """Role a person plays relative to a case."""

    SUSPECT = "suspect"
    VICTIM = "victim"
    WITNESS = "witness"
    INVESTIGATOR = "investigator"
    OTHER = "other"


class StatementType(str, Enum):
    """How a statement was captured."""

    WRITTEN = "written"
    VERBAL = "verbal"
    RECORDED = "recorded"
    TRANSCRIBED = "transcribed"


# ═══════════════════════════════════════════════════════════════════════════
# Person
# ═══════════════════════════════════════════════════════════════════════════


class PersonBase(BaseModel):
    """Fields shared across person models."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    name: str = Field(..., min_length=1, max_length=512)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(None, max_length=32)
    description: Optional[str] = None
    person_type: PersonType = Field(PersonType.OTHER)
    metadata: dict[str, Any] = Field(default_factory=dict)


class PersonCreate(PersonBase):
    """Payload for creating a new person record."""
    pass


class PersonUpdate(BaseModel):
    """Partial update payload for a person."""

    model_config = ConfigDict(use_enum_values=True)

    name: Optional[str] = Field(None, max_length=512)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(None, max_length=32)
    description: Optional[str] = None
    person_type: Optional[PersonType] = None
    metadata: Optional[dict[str, Any]] = None


class PersonInDB(PersonBase):
    """Person record as stored in the database."""

    id: UUID
    created_at: datetime
    updated_at: datetime


# ═══════════════════════════════════════════════════════════════════════════
# Case ↔ Person link
# ═══════════════════════════════════════════════════════════════════════════


class CasePersonLink(BaseModel):
    """Link between a case and a person (with role)."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    id: Optional[UUID] = None
    case_id: UUID
    person_id: UUID
    role: PersonType
    involvement_description: Optional[str] = None
    verification_status: VerificationStatus = Field(VerificationStatus.UNKNOWN)
    created_at: Optional[datetime] = None


# ═══════════════════════════════════════════════════════════════════════════
# Statement
# ═══════════════════════════════════════════════════════════════════════════


class StatementBase(BaseModel):
    """Fields shared across statement models."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    content: str = Field(..., min_length=1, description="Full statement text.")
    summary: Optional[str] = None
    statement_date: Optional[datetime] = None
    statement_type: StatementType = Field(StatementType.WRITTEN)
    verification_status: VerificationStatus = Field(VerificationStatus.UNKNOWN)
    extracted_claims: list[Any] = Field(default_factory=list)
    extracted_timeline: list[Any] = Field(default_factory=list)
    contradictions: list[Any] = Field(default_factory=list)
    original_file_path: Optional[str] = None


class StatementCreate(StatementBase):
    """Payload for creating a new statement."""

    person_id: UUID
    case_id: UUID


class StatementInDB(StatementBase):
    """Statement as stored in the database."""

    id: UUID
    person_id: UUID
    case_id: UUID
    created_at: datetime
    updated_at: datetime
