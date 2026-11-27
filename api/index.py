"""
CrimeGraph AI - Vercel Serverless Function Entry Point.
Exposes the FastAPI application as `app` for Vercel's Python runtime.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Add project root and rebuild directory to Python path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

REBUILD_DIR = ROOT_DIR / "rebuild"
if str(REBUILD_DIR) not in sys.path:
    sys.path.insert(0, str(REBUILD_DIR))

# Signal Vercel serverless environment
os.environ.setdefault("VERCEL", "1")

# Import the FastAPI application
from rebuild.backend.app.main import app as fastapi_app

# Expose app for Vercel
app = fastapi_app
