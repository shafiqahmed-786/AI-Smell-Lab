"""Shared FastAPI dependencies / helpers."""
from __future__ import annotations

import os

DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"


def cors_origins() -> list[str]:
    return [o.strip().rstrip("/") for o in os.environ.get("SMELL_LAB_CORS_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]


def cors_origin_regex() -> str | None:
    val = os.environ.get("SMELL_LAB_CORS_ORIGIN_REGEX", "").strip()
    return val or None
