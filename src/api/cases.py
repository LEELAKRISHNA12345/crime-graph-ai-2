"""
Cases API endpoints for CrimeGraph AI.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from src.db.repository import get_repository

router = APIRouter(prefix="/cases", tags=["Cases"])


class CreateCaseRequest(BaseModel):
    title: str = Field(..., example="Downtown Jewelry District Breach")
    crime_category: str = Field(..., example="Commercial Burglary")
    description: str = Field(..., example="Forced rear entry through masonry wall.")
    status: str = Field("active", example="active")


class CaseResponse(BaseModel):
    id: str
    case_number: str
    title: str
    crime_category: str
    description: str
    status: str
    version: int


@router.post("", response_model=Dict[str, Any], status_code=status.HTTP_201_CREATED)
def create_case(req: CreateCaseRequest):
    repo = get_repository()
    case_number = f"INV-2026-{str(uuid4())[:6].upper()}"
    record = {
        "title": req.title,
        "crime_category": req.crime_category,
        "description": req.description,
        "case_number": case_number,
        "status": req.status,
    }
    saved = repo.save_case(record)
    return saved


@router.get("", response_model=List[Dict[str, Any]])
def list_cases(status: Optional[str] = None):
    repo = get_repository()
    return repo.list_cases(status=status)


@router.get("/{case_id}", response_model=Dict[str, Any])
def get_case(case_id: str):
    repo = get_repository()
    case = repo.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case
