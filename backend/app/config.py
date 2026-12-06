"""Application settings for SkillPath AI."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'skillpath.db').as_posix()}")
SECRET_KEY = os.getenv("SKILLPATH_SECRET_KEY", "skillpath-ai-dev-secret-change-in-production")
TOKEN_EXPIRE_HOURS = int(os.getenv("SKILLPATH_TOKEN_HOURS", "72"))
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000").split(",")
    if origin.strip()
]
