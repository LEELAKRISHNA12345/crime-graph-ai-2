"""
CrimeGraph AI - Vercel Serverless Function Entry Point (Root Scope).
Exposes the FastAPI application as `app` for Vercel's Python runtime.
"""

from __future__ import annotations

import os
import sys
import types
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
TASK_DIR = CURRENT_DIR.parent

# Add TASK_DIR and rebuild to sys.path
for candidate in [TASK_DIR, TASK_DIR / "rebuild", CURRENT_DIR]:
    candidate_str = str(candidate)
    if candidate.exists() and candidate_str not in sys.path:
        sys.path.insert(0, candidate_str)

# Ensure 'rebuild' module alias exists
if "rebuild" not in sys.modules:
    target_path = TASK_DIR if (TASK_DIR / "backend").exists() else (TASK_DIR / "rebuild")
    rebuild_mod = types.ModuleType("rebuild")
    rebuild_mod.__path__ = [str(target_path)]
    sys.modules["rebuild"] = rebuild_mod

os.environ.setdefault("VERCEL", "1")

# Import the FastAPI application
from rebuild.backend.app.main import app as fastapi_app

app = fastapi_app
