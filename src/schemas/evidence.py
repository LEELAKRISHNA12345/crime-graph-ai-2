"""
Pydantic v2 models for **evidence** and **forensic reports**.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ── Enumerations ──────────────────────────────────────────────────────────


class EvidenceType(str, Enum):
    """Classification of evidence."""

    PHYSICAL = "physical"
    DIGITAL = "digital"
    DOCUMENTARY = "documentary"
    TESTIMONIAL = "testimonial"
    FORENSIC = "forensic"
    FINANCIAL = "financial"
    MULTIMEDIA = "multimedia"


class VerificationStatus(str, Enum):
    """Verification state of an entity according to CrimeGraph AI evidential standards."""

    REPORTED = "REPORTED"
    OBSERVED = "OBSERVED"
    DOCUMENTED = "DOCUMENTED"
    EXPERT_REPORTED = "EXPERT_REPORTED"
    CORROBORATED = "CORROBORATED"
    DISPUTED = "DISPUTED"
    UNVERIFIED = "UNVERIFIED"
    AI_HYPOTHESIS = "AI_HYPOTHESIS"
    # Backward compatibility aliases
    VERIFIED = "verified"
    UNKNOWN = "unknown"


# ── Chain-of-custody entry ────────────────────────────────────────────────


class CustodyEntry(BaseModel):
    """Single entry in an evidence chain-of-custody log."""

    handler: str = Field(..., description="Person or entity handling the evidence.")
    action: str = Field(..., description="Action performed (e.g. collected, transferred).")
    timestamp: datetime
    notes: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════
# Evidence
# ═══════════════════════════════════════════════════════════════════════════


class EvidenceBase(BaseModel):
    """Fields shared across evidence create / update / read."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    evidence_type: EvidenceType = Field(..., description="Category of evidence.")
    title: str = Field(..., min_length=1, max_length=512)
    description: Optional[str] = None
    verification_status: VerificationStatus = Field(VerificationStatus.UNKNOWN)
    storage_path: Optional[str] = None
    storage_bucket: Optional[str] = None
    file_type: Optional[str] = Field(None, max_length=64)
    file_size: Optional[int] = Field(None, ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)
    chain_of_custody: list[CustodyEntry] = Field(default_factory=list)
    collected_at: Optional[datetime] = None
    collected_by: Optional[str] = None


class EvidenceCreate(EvidenceBase):
    """Payload for creating a new evidence record."""

    case_id: UUID = Field(..., description="Case this evidence belongs to.")


class EvidenceUpdate(BaseModel):
    """Partial update payload for evidence."""

    model_config = ConfigDict(use_enum_values=True)

    evidence_type: Optional[EvidenceType] = None
    title: Optional[str] = Field(None, max_length=512)
    description: Optional[str] = None
    verification_status: Optional[VerificationStatus] = None
    storage_path: Optional[str] = None
    storage_bucket: Optional[str] = None
    file_type: Optional[str] = None
    file_size: Optional[int] = Field(None, ge=0)
    metadata: Optional[dict[str, Any]] = None
    chain_of_custody: Optional[list[CustodyEntry]] = None
    collected_at: Optional[datetime] = None
    collected_by: Optional[str] = None


class EvidenceInDB(EvidenceBase):
    """Evidence record as persisted in the database."""

    id: UUID
    case_id: UUID
    version: int = 1
    created_at: datetime
    updated_at: datetime


# ═══════════════════════════════════════════════════════════════════════════
# Forensic Reports
# ═══════════════════════════════════════════════════════════════════════════


class ForensicReportBase(BaseModel):
    """Fields shared across forensic report models."""

    model_config = ConfigDict(from_attributes=True, use_enum_values=True)

    report_type: str = Field(..., min_length=1, max_length=256)
    laboratory: Optional[str] = Field(None, max_length=512)
    examiner: Optional[str] = Field(None, max_length=512)
    findings: Optional[str] = None
    conclusions: Optional[str] = None
    limitations: Optional[str] = None
    methodology: Optional[str] = Field(None, max_length=512)
    report_date: Optional[date] = None
    verification_status: VerificationStatus = Field(VerificationStatus.UNKNOWN)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ForensicReportCreate(ForensicReportBase):
    """Payload for creating a forensic report."""

    evidence_id: UUID
    case_id: UUID


class ForensicReportInDB(ForensicReportBase):
    """Forensic report as stored in the database."""

    id: UUID
    evidence_id: UUID
    case_id: UUID
    created_at: datetime
