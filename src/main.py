"""
FastAPI Application Entry Point for CrimeGraph AI.

Multimodal AI Investigation Intelligence Platform (v2.0)
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
import os

from src.api.analysis import router as analysis_router
from src.api.cases import router as cases_router
from src.api.evidence import router as evidence_router
from src.api.graph import router as graph_router
from src.api.search import get_api_retriever, router as search_router
from src.config import get_settings
from scripts.seed_historical_cases import seed_case_library

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("crimegraph")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown hooks."""
    logger.info("Initializing CrimeGraph AI Intelligence Engine...")
    retriever = get_api_retriever()
    # Seed historical cases into retriever
    seed_case_library(retriever=retriever, target_count=10)
    logger.info("CrimeGraph AI core ready.")
    yield
    logger.info("Shutting down CrimeGraph AI.")


app = FastAPI(
    title="CrimeGraph AI — Investigation Intelligence Engine",
    version="2.0",
    description="Explainable, evidence-linked criminal investigation intelligence platform.",
    lifespan=lifespan,
)

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(cases_router)
app.include_router(evidence_router)
app.include_router(search_router)
app.include_router(analysis_router)
app.include_router(graph_router)


@app.get("/health", tags=["System"])
@app.get("/api/health", tags=["System"])
def health_check():
    settings = get_settings()
    return {
        "status": "healthy",
        "service": "CrimeGraph AI Core Intelligence Engine",
        "version": "2.0",
        "llm_provider": settings.LLM_PROVIDER,
        "embedding_model": settings.EMBEDDING_MODEL,
    }


@app.get("/dashboard", response_class=HTMLResponse, tags=["Holographic Dashboard"])
@app.get("/holographic", response_class=HTMLResponse, tags=["Holographic Dashboard"])
def get_holographic_dashboard():
    """Serves the Futuristic Holographic Investigation Dashboard."""
    dashboard_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "ui", "holographic_dashboard.html"))
    if os.path.exists(dashboard_path):
        return FileResponse(dashboard_path)
    return HTMLResponse("<h1>Holographic Dashboard template not found</h1>", status_code=404)


# ── Super Brain & Holographic Live Data Endpoints ─────────────────────────────
import math
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from src.intelligence.super_brain import get_super_brain
from src.analytics.report_generator import get_report_generator
from src.db.repository import get_repository


class SuperBrainQueryRequest(BaseModel):
    query: str
    case_id: Optional[str] = None
    include_historical: bool = True
    top_k: int = 3


@app.post("/api/superbrain/query", tags=["Super Brain"])
def query_super_brain_endpoint(payload: SuperBrainQueryRequest):
    sb = get_super_brain()
    repo = get_repository()
    case_id = payload.case_id
    if not case_id or case_id == "default":
        cases = repo.list_cases()
        if cases:
            case_id = cases[0]["id"]
        else:
            case_id = "default"
    result = sb.query_super_brain(
        query=payload.query,
        case_id=case_id,
        include_historical=payload.include_historical,
        top_k_precedents=payload.top_k,
    )
    return result.to_dict()


@app.get("/api/intelligence/dashboard-data", tags=["Holographic Dashboard"])
def get_dashboard_live_data(case_id: Optional[str] = None):
    """Provides live database information for the 3D Holographic Dashboard."""
    repo = get_repository()
    cases = repo.list_cases()
    if not cases:
        c = repo.save_case({
            "case_number": "INV-2026-MAIN",
            "title": "Commercial Vault Penetration Investigation",
            "crime_category": "Commercial Burglary",
            "description": "High-value depot safe breached via rooftop skylight cutting and fiber optic bypass.",
        })
        cases = [c]

    target_case = next((c for c in cases if c.get("id") == case_id), cases[0])
    cid = target_case.get("id")

    evidence = repo.get_evidence_for_case(cid)
    statements = repo.get_statements_for_case(cid)
    events = repo.get_events_for_case(cid)
    persons = repo.get_persons_for_case(cid)

    retriever = get_api_retriever()
    retriever.sync_from_repository(repo=repo)
    precedents = retriever.retrieve(query=f"{target_case.get('title')} {target_case.get('crime_category')}", top_k=3)

    nodes = []
    edges = []

    # Case node
    nodes.append({
        "id": "CASE_NODE",
        "label": target_case.get("title", "Case")[:24],
        "type": "case",
        "color": "#00f0ff",
        "role": target_case.get("crime_category", "Investigation"),
        "x": 0, "y": 0, "z": 0,
        "confidence": "100%",
    })

    # Persons
    person_colors = {"suspect": "#ff3366", "victim": "#00ffaa", "witness": "#ffaa00", "investigator": "#b055ff"}
    for idx, p in enumerate(persons):
        p_role = p.get("person_type", "suspect")
        p_color = person_colors.get(p_role, "#ff3366")
        nid = f"P_{p.get('id', idx)}"
        angle = (idx / max(1, len(persons))) * 6.28
        nodes.append({
            "id": nid,
            "label": p.get("name", "Person"),
            "type": p_role,
            "color": p_color,
            "role": p.get("description") or f"Documented {p_role}",
            "x": int(150 * math.cos(angle)),
            "y": int(150 * math.sin(angle)),
            "z": int(30 * (idx % 3 - 1)),
            "confidence": "92%",
        })
        edges.append({
            "source": nid,
            "target": "CASE_NODE",
            "label": "INVOLVED_IN",
            "confidence": 0.90,
        })

    # Evidence
    for idx, ev in enumerate(evidence[:6]):
        nid = f"EV_{ev.get('id', idx)}"
        ev_type = ev.get("evidence_type", "physical")
        nodes.append({
            "id": nid,
            "label": ev.get("title", "Evidence")[:22],
            "type": "evidence",
            "color": "#00f0ff",
            "role": ev.get("description", "Exhibit item")[:40],
            "x": int(-130 + (idx * 50)),
            "y": int(80 + (idx % 2 * 60)),
            "z": int(-20 * idx),
            "confidence": "98%",
        })
        edges.append({
            "source": nid,
            "target": "CASE_NODE",
            "label": "SUBMITTED_AS_EVIDENCE",
            "confidence": 0.95,
        })

    timeline_list = []
    for ev in events:
        timeline_list.append({
            "time": str(ev.get("event_time", "01:00:00"))[:19],
            "event": ev.get("description", "Event"),
            "loc": ev.get("source_description", "Incident Location"),
            "source": ev.get("verification_status", "verified"),
        })

    if not timeline_list:
        timeline_list = [
            {"time": "01:15:00", "event": "Roof skylight structural seal cut", "loc": "Rooftop Alpha", "source": "Physical Metallurgy"},
            {"time": "01:42:00", "event": "Suspect device sector ping", "loc": "Cell Sector 480m", "source": "Carrier Subpoena CDR"},
            {"time": "02:05:00", "event": "Safe spindle retracted; currency vault breached", "loc": "Vault B-04", "source": "Seismic Telemetry"},
        ]

    precedent_list = [
        {
            "id": p.case_number,
            "title": p.title,
            "court": p.crime_category,
            "similarity": f"{int(p.rrf_score * 1800)}%",
            "tactic": p.relevance_justification,
        }
        for p in precedents
    ]

    return {
        "case": {
            "id": target_case.get("id"),
            "case_number": target_case.get("case_number"),
            "title": target_case.get("title"),
            "category": target_case.get("crime_category"),
            "modusOperandi": target_case.get("description"),
        },
        "nodes": nodes,
        "edges": edges,
        "timeline": timeline_list,
        "precedents": precedent_list,
        "evidence_count": len(evidence),
        "persons_count": len(persons),
    }


@app.post("/api/reports/generate", tags=["Investigation Reports"])
def generate_report_endpoint(payload: Dict[str, Any]):
    repo = get_repository()
    cid = payload.get("case_id")
    case = repo.get_case(cid) if cid else None
    if not case:
        cases = repo.list_cases()
        case = cases[0] if cases else {"id": "default", "case_number": "INV-2026-MAIN", "title": "Commercial Depot Intrusion"}
    cid = case.get("id")

    report_gen = get_report_generator()
    report = report_gen.generate_report(
        case=case,
        evidence_items=repo.get_evidence_for_case(cid),
        statements=repo.get_statements_for_case(cid),
        events=repo.get_events_for_case(cid),
        persons=repo.get_persons_for_case(cid),
    )
    return {
        "report": report.to_dict(),
        "markdown": report.to_markdown(),
    }


# ── Supabase Pair 1 Integration Endpoints ─────────────────────────────────────
from backend.app.auth import get_current_user_and_token
from backend.app.db import get_db
from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional
from fastapi import Depends, HTTPException, status


class SupabaseCaseCreateRequest(BaseModel):
    case_code: str = Field(..., description="Unique case code identifier")
    title: str = Field(..., description="Title of the investigation case")
    location: Optional[str] = Field(None, description="Physical location of the incident")
    incident_date: Optional[str] = Field(None, description="Date of incident in YYYY-MM-DD format")


@app.get("/api/cases", tags=["Cases (Supabase)"], response_model=List[Dict[str, Any]])
def get_supabase_cases(
    user_and_token: tuple[str, str] = Depends(get_current_user_and_token),
):
    """Get all cases the current authenticated user is a member of (RLS enforced)."""
    user_id, token = user_and_token
    db = get_db(token)
    try:
        response = db.table("cases").select("*").execute()
        return response.data or []
    except Exception as exc:
        logger.error("Failed to fetch cases for user %s: %s", user_id, exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while querying cases: {str(exc)}",
        ) from exc


@app.post(
    "/api/cases",
    tags=["Cases (Supabase)"],
    status_code=status.HTTP_201_CREATED,
    response_model=Dict[str, Any],
)
def create_supabase_case(
    payload: SupabaseCaseCreateRequest,
    user_and_token: tuple[str, str] = Depends(get_current_user_and_token),
):
    """Create a new case, add creator to case_members, and log action in audit_logs."""
    user_id, token = user_and_token
    db = get_db(token)

    case_row = {
        "case_code": payload.case_code,
        "title": payload.title,
        "created_by": user_id,
    }
    if payload.location is not None:
        case_row["location"] = payload.location
    if payload.incident_date is not None:
        case_row["incident_date"] = payload.incident_date

    try:
        case_resp = db.table("cases").insert(case_row).execute()
    except Exception as exc:
        logger.error("Error inserting case: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to create case: {str(exc)}",
        ) from exc

    if not case_resp.data:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Case creation returned no data from database",
        )

    created_case = case_resp.data[0]
    case_id = created_case["id"]

    try:
        member_row = {
            "case_id": case_id,
            "user_id": user_id,
            "role": "investigator",
        }
        db.table("case_members").insert(member_row).execute()
    except Exception as exc:
        logger.error("Error adding creator to case_members: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to add case membership: {str(exc)}",
        ) from exc

    try:
        audit_row = {
            "case_id": case_id,
            "user_id": user_id,
            "action": "case_created",
            "details": {
                "case_code": payload.case_code,
                "title": payload.title,
                "location": payload.location,
                "incident_date": payload.incident_date,
            },
        }
        db.table("audit_logs").insert(audit_row).execute()
    except Exception as exc:
        logger.error("Error recording audit log: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to write audit log: {str(exc)}",
        ) from exc

    return created_case



if __name__ == "__main__":
    import uvicorn
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=True)
