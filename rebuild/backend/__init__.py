"""
CrimeGraph AI Rebuild Backend Package.
Ensures seamless compatibility when deployed as a root module or under 'rebuild'.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

# If 'rebuild' is not already registered in sys.modules, provide a dynamic namespace alias.
# This ensures that 'from rebuild.backend.app...' works seamlessly whether the repository
# root or the 'rebuild' directory is used as the deployment root on Vercel.
if "rebuild" not in sys.modules:
    rebuild_root = Path(__file__).resolve().parent.parent
    rebuild_mod = types.ModuleType("rebuild")
    rebuild_mod.__path__ = [str(rebuild_root)]
    sys.modules["rebuild"] = rebuild_mod
