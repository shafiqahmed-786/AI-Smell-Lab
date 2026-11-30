"""Reproducibility manifest: hashes, versions, seeds, methodology."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import platform
from pathlib import Path


def sha256_file(path: Path | str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def library_versions(names=("numpy", "scipy", "pandas", "scikit-learn", "joblib", "matplotlib", "streamlit",
                            "rdkit", "pyserial", "plotly")) -> dict[str, str | None]:
    import importlib.metadata as md

    out: dict[str, str | None] = {}
    for n in names:
        try:
            out[n] = md.version(n)
        except md.PackageNotFoundError:
            out[n] = None
    return out


def build_manifest(**sections) -> dict:
    return {"created_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "python": platform.python_version(), "platform": platform.platform(),
            "libraries": library_versions(), **sections}


def write_manifest(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, sort_keys=False, default=str))
