"""Runtime settings (env)."""
from __future__ import annotations

import os

# IIS virtual app e.g. /E-Data — empty for http://host:8080/
ROOT_PATH: str = os.getenv("DENSHI_WEB_ROOT_PATH", "").rstrip("/")
