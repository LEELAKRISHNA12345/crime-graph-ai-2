"""
Configuration module for CrimeGraph AI Supabase integration.
Loads SUPABASE_URL and SUPABASE_ANON_KEY from environment or .env file.
"""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Locate and load .env from current directory or project root
current_dir = Path(__file__).resolve().parent
for env_path in [current_dir / ".env", current_dir.parent / ".env", current_dir.parent.parent / ".env"]:
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
        break
else:
    load_dotenv()

SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
SUPABASE_ANON_KEY: str = os.getenv("SUPABASE_ANON_KEY", "")
