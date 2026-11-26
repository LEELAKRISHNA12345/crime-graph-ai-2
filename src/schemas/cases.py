"""
Pydantic v2 models for **cases**.

Covers creation, update, database representation, and rich
query responses that include related entities.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ── Enumerations ──────────────────────────────────────────────────────────


class CaseStatus(str, Enum):
    """Lifecycle status of a criminal case."""

    ACTIVE = "active"
    HISTORICAL = "historical"
    CLOSED = "closed"
    COLD = "cold"


class CrimeCategory(str, Enum):
    """High-level crime classification."""

    HOMICIDE = "homicide"
    ASSAULT = "assault"
    ROBBERY = "robbery"
    BURGLARY = "burglary"
    THEFT = "theft"
    FRAUD = "fraud"
    ARSON = "arson"
    KIDNAPPING = "kidnapping"
    SEXUAL_ASSAULT = "sexual_assault"
    DRUG_OFFENSE = "drug_offense"
    CYBERCRIME = "cybercrime"
    ORGANIZED_CRIME = "organized_crime"
    TERRORISM = "terrorism"
    WHITE_COLLAR = "white_collar"
    MISSING_PERSON = "missing_person"
    COLD_CASE = "cold_case"
    OTHER = "other"


# ── Base / shared fields ─────────────────────────────────────────────────


class CaseBase(BaseModel):
    """Fields shared across case create / update / read models."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    title: str = Field(
        ..., min_length=1, max_length=512, description="Short descriptive title."
    )
    crime_category: CrimeCategory = Field(
        ..., description="High-level category of the crime."
    )
    description: Optional[str] = Field(
        None, description="Detailed narrative description."
    )
    status: CaseStatus = Field(
        CaseStatus.ACTIVE, description="Current status of the case."
    )
    date_occurred: Optional[datetime] = Field(
        None, description="Date/time the crime occurred."
    )
    date_reported: Optional[datetime] = Field(
        None, description="Date/time the crime was reported."
    )
    outcome: Optional[str] = Field(
        None, description="Outcome or resolution summary."
    )


# ── Create ────────────────────────────────────────────────────────────────


class CaseCreate(CaseBase):
    """Payload for creating a new case."""

    case_number: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique case reference number.",
    )


# ── Update ────────────────────────────────────────────────────────────────


class CaseUpdate(BaseModel):
    """Partial update payload — all fields optional."""

    model_config = ConfigDict(use_enum_values=True)

    title: Optional[str] = Field(None, max_length=512)
    crime_category: Optional[CrimeCategory] = None
    description: Optional[str] = None
    status: Optional[CaseStatus] = None
    date_occurred: Optional[datetime] = None
    date_reported: Optional[datetime] = None
    outcome: Optional[str] = None


# ── Database representation ──────────────────────────────────────────────


class CaseInDB(CaseBase):
    """Full case record as stored in the database."""

    id: UUID
    case_number: str
    version: int = 1
    created_at: datetime
    updated_at: datetime


# ── Rich response with relations ─────────────────────────────────────────


class CaseWithRelations(CaseInDB):
    """
    Case with eagerly-loaded related entities.

    Used for detailed single-case API responses.
    """

    persons: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Persons linked to this case with their roles.",
    )
    evidence: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Evidence items attached to the case.",
    )
    locations: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Locations relevant to the case.",
    )
    events: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Timeline events associated with the case.",
    )
    findings: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Investigation findings and conclusions.",
    )
