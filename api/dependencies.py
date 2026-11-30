"""Shared FastAPI dependencies / helpers."""
from __future__ import annotations

import os

DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"


def cors_origins() -> list[str]:
    return [o.strip() for o in os.environ.get("SMELL_LAB_CORS_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]
