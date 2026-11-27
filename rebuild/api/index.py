"""
CrimeGraph AI - Vercel Serverless Function Entry Point (Rebuild Scope).
Exposes the FastAPI application as `app` for Vercel's Python runtime.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REBUILD_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = REBUILD_DIR.parent

for p in (ROOT_DIR, REBUILD_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

os.environ.setdefault("VERCEL", "1")

from rebuild.backend.app.main import app as fastapi_app

app = fastapi_app
