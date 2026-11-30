"""Local experiment history (JSON lines).  No accounts, no uploads kept; inputs are stored only on request."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from smell_lab import config as C


def log_run(kind: str, config: dict, summary: dict, store_inputs: bool = False, inputs: dict | None = None,
            path: Path | None = None) -> dict:
    path = path or (C.HISTORY_DIR / "history.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = {"utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "kind": kind, "model_version": C.MODEL_VERSION,
           "config": config, "summary": summary}
    if store_inputs and inputs:
        rec["inputs"] = inputs
    with open(path, "a") as f:
        f.write(json.dumps(rec, default=float) + "\n")
    return rec


def read_history(path: Path | None = None, limit: int = 200) -> list[dict]:
    path = path or (C.HISTORY_DIR / "history.jsonl")
    if not Path(path).exists():
        return []
    lines = Path(path).read_text().splitlines()[-limit:]
    return [json.loads(x) for x in lines if x.strip()]
