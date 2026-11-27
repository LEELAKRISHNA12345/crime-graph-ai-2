"""
CrimeGraph AI - Vercel Serverless Function Entry Point.
Exposes the FastAPI application as `app` for Vercel's Python runtime.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Identify task and root directories in Vercel environment
CURRENT_DIR = Path(__file__).resolve().parent
TASK_DIR = CURRENT_DIR.parent
CWD = Path.cwd()

# Ensure all potential parent paths are in sys.path
for candidate in [TASK_DIR, CWD, CURRENT_DIR, TASK_DIR / "rebuild", CWD / "rebuild"]:
    candidate_str = str(candidate)
    if candidate.exists() and candidate_str not in sys.path:
        sys.path.insert(0, candidate_str)

# Set VERCEL environment flag
os.environ.setdefault("VERCEL", "1")

# Attempt robust imports
try:
    from rebuild.backend.app.main import app as fastapi_app
except ModuleNotFoundError:
    # Fallback if Vercel packages without rebuild prefix
    try:
        from backend.app.main import app as fastapi_app
    except ModuleNotFoundError:
        task_contents = [p.name for p in TASK_DIR.iterdir()] if TASK_DIR.exists() else []
        raise ModuleNotFoundError(
            f"Failed to import CrimeGraph backend. sys.path={sys.path}, "
            f"TASK_DIR exists={TASK_DIR.exists()}, contents={task_contents}"
        )

# Expose app for Vercel ASGI runtime
app = fastapi_app
