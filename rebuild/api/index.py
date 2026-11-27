"""
CrimeGraph AI - Vercel Serverless Function Entry Point (Rebuild Scope).
Exposes the FastAPI application as `app` for Vercel's Python runtime.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
REBUILD_DIR = CURRENT_DIR.parent
ROOT_DIR = REBUILD_DIR.parent
CWD = Path.cwd()

for candidate in [ROOT_DIR, REBUILD_DIR, CWD, CURRENT_DIR, REBUILD_DIR / "backend"]:
    candidate_str = str(candidate)
    if candidate.exists() and candidate_str not in sys.path:
        sys.path.insert(0, candidate_str)

os.environ.setdefault("VERCEL", "1")

try:
    from rebuild.backend.app.main import app as fastapi_app
except ModuleNotFoundError:
    try:
        from backend.app.main import app as fastapi_app
    except ModuleNotFoundError:
        task_contents = [p.name for p in REBUILD_DIR.iterdir()] if REBUILD_DIR.exists() else []
        raise ModuleNotFoundError(
            f"Failed to import CrimeGraph backend in rebuild scope. sys.path={sys.path}, contents={task_contents}"
        )

app = fastapi_app
