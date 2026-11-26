"""
Root entry point for CrimeGraph AI FastAPI Application.
Exports the configured FastAPI app from backend.app.main.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Add project root and backend/app to sys.path
root_dir = Path(__file__).resolve().parent
backend_app_dir = root_dir / "backend" / "app"
for p in [str(root_dir), str(backend_app_dir)]:
    if p not in sys.path:
        sys.path.insert(0, p)

from backend.app.main import app  # noqa: F401

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
