"""
CrimeGraph AI Rebuild (Version 2)
FastAPI Main Application Entry Point with Routers & Interactive Dashboard.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from rebuild.backend.app.api.cases import router as cases_router
from rebuild.backend.app.api.case_reader import router as case_reader_router
from rebuild.backend.app.api.completion import router as completion_router
from rebuild.backend.app.api.evidence import router as evidence_router
from rebuild.backend.app.api.extraction import router as extraction_router
from rebuild.backend.app.api.intelligence import router as intelligence_router
from rebuild.backend.app.api.super_brain import router as super_brain_router
from rebuild.backend.app.core.config import get_settings
from rebuild.backend.app.core.security import InvestigatorContext, get_current_investigator
from rebuild.backend.app.db.database import get_db
from rebuild.backend.app.db.neo4j_client import get_neo4j_client

logger = logging.getLogger("crimegraph.api")
settings = get_settings()

STATIC_DIR = Path(__file__).resolve().parent / "static"
DASHBOARD_HTML = STATIC_DIR / "dashboard.html"
CASE_READER_HTML = STATIC_DIR / "case_reader.html"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle hooks: verify database and graph readiness on launch."""
    logger.info("Initializing CrimeGraph AI (Version 2 Rebuild)...")
    db = get_db()
    neo4j = get_neo4j_client()
    db_health = db.check_health()
    graph_health = neo4j.check_health()
    logger.info(f"Relational Engine: {db_health.get('status')}")
    logger.info(f"Graph Engine: {graph_health.get('status')}")
    yield
    neo4j.close()
    logger.info("CrimeGraph AI services safely stopped.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Criminal Investigation Intelligence Platform (Version 2 Rebuild) with Hybrid RAG, Neo4j, and Super Brain.",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers under /api/v2
app.include_router(cases_router, prefix=settings.API_PREFIX)
app.include_router(case_reader_router, prefix=settings.API_PREFIX)
app.include_router(evidence_router, prefix=settings.API_PREFIX)
app.include_router(extraction_router, prefix=settings.API_PREFIX)
app.include_router(intelligence_router, prefix=settings.API_PREFIX)
app.include_router(super_brain_router, prefix=settings.API_PREFIX)
app.include_router(completion_router, prefix=settings.API_PREFIX)


@app.get("/", response_class=HTMLResponse)
def get_dashboard_root():
    """Serves the interactive 3-panel Investigation Dashboard."""
    if DASHBOARD_HTML.exists():
        return FileResponse(str(DASHBOARD_HTML))
    return HTMLResponse("<h1>CrimeGraph AI Rebuild</h1><p>Dashboard HTML not found.</p>")


# Alias for backwards compatibility with tests
get_root = get_dashboard_root


@app.get("/dashboard", response_class=HTMLResponse)
def get_dashboard_view():
    """Alias for dashboard UI."""
    return get_dashboard_root()


@app.get("/case-reader/{case_id}/{evidence_id}", response_class=HTMLResponse)
def get_case_reader_file_page(case_id: str, evidence_id: str):
    """Serves the interactive Case Reader workspace focused on a specific evidence exhibit."""
    if CASE_READER_HTML.exists():
        return FileResponse(str(CASE_READER_HTML))
    return HTMLResponse("<h1>CrimeGraph AI Rebuild</h1><p>Case Reader HTML not found.</p>", status_code=404)


@app.get("/case-reader/{case_id}", response_class=HTMLResponse)
def get_case_reader_page(case_id: str):
    """Serves the interactive Case Reader document view."""
    if CASE_READER_HTML.exists():
        return FileResponse(str(CASE_READER_HTML))
    return HTMLResponse("<h1>CrimeGraph AI Rebuild</h1><p>Case Reader HTML not found.</p>", status_code=404)


@app.get("/case-reader", response_class=HTMLResponse)
def get_case_reader_root():
    """Serves the interactive Case Reader document view (case ID passed in query or localStorage)."""
    if CASE_READER_HTML.exists():
        return FileResponse(str(CASE_READER_HTML))
    return HTMLResponse("<h1>CrimeGraph AI Rebuild</h1><p>Case Reader HTML not found.</p>", status_code=404)


@app.get(f"{settings.API_PREFIX}/info")
def get_api_info():
    """API metadata and system principles."""
    return {
        "platform": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "operational",
        "documentation": "/docs",
        "api_prefix": settings.API_PREFIX,
        "principles": [
            "Accuracy before features",
            "Evidence before assumptions",
            "Explainability and zero fabrication",
            "Presumption of innocence",
        ],
    }


@app.get(f"{settings.API_PREFIX}/health")
def get_health():
    """Comprehensive health check for relational DB, graph store, and storage."""
    db = get_db()
    neo4j = get_neo4j_client()

    db_health = db.check_health()
    graph_health = neo4j.check_health()
    is_overall_healthy = db_health.get("status") == "healthy"

    return {
        "status": "healthy" if is_overall_healthy else "degraded",
        "timestamp": db_health.get("timestamp"),
        "relational_database": db_health,
        "graph_database": graph_health,
        "evidence_storage_path": str(settings.EVIDENCE_DIR),
        "app_env": settings.APP_ENV,
    }


@app.get(f"{settings.API_PREFIX}/system/status")
def get_system_status(
    investigator: InvestigatorContext = Depends(get_current_investigator)
):
    """Returns active investigator session info and platform status."""
    return {
        "session": {
            "badge_number": investigator.badge_number,
            "investigator_name": investigator.full_name,
            "role": investigator.role,
            "organization": investigator.organization,
        },
        "modules": {
            "case_manager": "active",
            "evidence_hub": "active",
            "intelligence_engine": "active",
            "investigation_dashboard": "active",
        },
    }
