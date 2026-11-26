"""
Investigation Analysis & Reasoning API endpoints for CrimeGraph AI.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.analytics.engine import InvestigationAnalyticsEngine
from src.api.search import get_api_retriever
from src.db.repository import get_repository
from src.llm.reasoning import InvestigationReasoningEngine

router = APIRouter(prefix="/analysis", tags=["Investigation Analysis"])


class RunAnalysisRequest(BaseModel):
    case_id: str


@router.post("/run", response_model=Dict[str, Any])
def run_case_analysis(req: RunAnalysisRequest):
    repo = get_repository()
    case = repo.get_case(req.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found.")

    retriever = get_api_retriever()
    reasoning = InvestigationReasoningEngine(retriever=retriever)
    analytics = InvestigationAnalyticsEngine(reasoning_engine=reasoning, retriever=retriever)

    evidence_items = repo.get_evidence_for_case(req.case_id)
    statements = repo.get_statements_for_case(req.case_id)
    events = repo.get_events_for_case(req.case_id)

    full_report = analytics.run_full_analytics_suite(
        case_id=req.case_id,
        case_title=case.get("title", "Untitled"),
        crime_category=case.get("crime_category", "General"),
        case_description=case.get("description", ""),
        evidence_items=evidence_items,
        statements=statements,
        events=events,
        kg=None,
    )
    return full_report
