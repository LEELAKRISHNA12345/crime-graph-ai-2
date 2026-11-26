"""
Evidence API endpoints for CrimeGraph AI.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from src.db.repository import get_repository
from src.evidence.digital_processor import DigitalEvidenceProcessor
from src.evidence.financial_processor import FinancialLocationProcessor
from src.evidence.forensic_processor import ForensicReportProcessor
from src.evidence.image_processor import ImageEvidenceProcessor
from src.evidence.statement_processor import StatementProcessor
from src.evidence.text_processor import TextEvidenceProcessor
from src.evidence.video_processor import VideoEvidenceProcessor

router = APIRouter(prefix="/evidence", tags=["Evidence"])

PROCESSORS = {
    "text": TextEvidenceProcessor(),
    "documentary": TextEvidenceProcessor(),
    "forensic": ForensicReportProcessor(),
    "image": ImageEvidenceProcessor(),
    "video": VideoEvidenceProcessor(),
    "digital": DigitalEvidenceProcessor(),
    "financial": FinancialLocationProcessor(),
    "testimonial": StatementProcessor(),
}


class IngestEvidenceRequest(BaseModel):
    case_id: str
    evidence_type: str = Field(..., description="text, forensic, image, video, digital, financial, testimonial")
    title: str
    description: str
    raw_content: Optional[str] = None
    verification_status: str = Field("unverified", description="verified, unverified, disputed")
    metadata: Dict[str, Any] = Field(default_factory=dict)


@router.post("", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
def ingest_evidence(req: IngestEvidenceRequest):
    repo = get_repository()
    case = repo.get_case(req.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Referenced case does not exist.")

    processor = PROCESSORS.get(req.evidence_type.lower(), PROCESSORS["text"])
    proc_result = processor.process(
        raw_content=req.raw_content or req.description,
        metadata=req.metadata,
    )

    record = {
        "case_id": req.case_id,
        "evidence_type": req.evidence_type,
        "title": req.title,
        "description": req.description,
        "verification_status": req.verification_status,
        "processed_result": proc_result.model_dump(),
        "metadata": req.metadata,
    }
    saved = repo.save_evidence(record)
    return saved


@router.get("/case/{case_id}", response_model=List[Dict[str, Any]])
def list_case_evidence(case_id: str):
    repo = get_repository()
    return repo.get_evidence_for_case(case_id)
