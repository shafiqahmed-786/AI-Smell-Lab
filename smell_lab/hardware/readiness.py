"""Gate for real-sensor classification.

Real-sensor classification stays DISABLED until a verified dataset of labelled physical
recordings exists AND a session-held-out evaluation has been recorded.  The thresholds are
deliberately conservative minimums, not a guarantee of accuracy.
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

MIN_CLASSES = 3
MIN_VALID_CYCLES_PER_CLASS = 60
MIN_SESSIONS_PER_CLASS = 3
MIN_DISTINCT_DAYS = 2
MIN_VALID_FRACTION = 0.9


def dataset_report(recordings_dir: Path) -> dict:
    per_class_cycles: dict[str, int] = defaultdict(int)
    per_class_sessions: dict[str, set] = defaultdict(set)
    days: set[str] = set()
    total = valid = 0
    simulated_sessions = 0
    for meta_path in sorted(Path(recordings_dir).glob("*.meta.json")):
        meta = json.loads(meta_path.read_text())
        if meta.get("mode") != "hardware":
            simulated_sessions += 1
            continue                                       # simulated-device recordings never count
        days.add(meta["started_utc"][:10])
        with open(meta["csv"], newline="") as f:
            for row in csv.DictReader(f):
                total += 1
                if row["valid"] == "1":
                    valid += 1
                    per_class_cycles[row["label"]] += 1
                    per_class_sessions[row["label"]].add(row["session_id"])
    reasons = []
    ok_classes = [c for c in per_class_cycles if per_class_cycles[c] >= MIN_VALID_CYCLES_PER_CLASS
                  and len(per_class_sessions[c]) >= MIN_SESSIONS_PER_CLASS]
    if len(ok_classes) < MIN_CLASSES:
        reasons.append(f"need >= {MIN_CLASSES} classes with >= {MIN_VALID_CYCLES_PER_CLASS} valid cycles in >= {MIN_SESSIONS_PER_CLASS} sessions (have {len(ok_classes)})")
    if len(days) < MIN_DISTINCT_DAYS:
        reasons.append(f"need recordings on >= {MIN_DISTINCT_DAYS} distinct days (have {len(days)})")
    if total and valid / total < MIN_VALID_FRACTION:
        reasons.append(f"valid fraction {valid / total:.2f} below {MIN_VALID_FRACTION}")
    if total == 0:
        reasons.append("no hardware recordings found")
    return {"hardware_rows": total, "valid_rows": valid, "classes": dict(per_class_cycles),
            "sessions_per_class": {k: len(v) for k, v in per_class_sessions.items()}, "distinct_days": sorted(days),
            "simulated_device_sessions_ignored": simulated_sessions, "ready_for_training": not reasons, "blocking_reasons": reasons}


def real_classification_enabled(recordings_dir: Path, evaluation_file: Path | None = None) -> tuple[bool, list[str]]:
    rep = dataset_report(recordings_dir)
    reasons = list(rep["blocking_reasons"])
    if not (evaluation_file and Path(evaluation_file).exists()):
        reasons.append("no session-held-out evaluation file recorded")
    return (not reasons), reasons
