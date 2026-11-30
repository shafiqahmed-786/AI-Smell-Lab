"""Download/verify the OpenPOM curated dataset.

Prefers the verified local copy at /tmp/openpom-check (Phase 1), otherwise
downloads from the official GitHub raw URL. Verifies row count and SHA256.
Never manufactures a dataset.
"""
from __future__ import annotations

import hashlib
import logging
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import DATASET_RAW_URL, DATASET_SHA256, EXPECTED_ROWS, RAW_DATA

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
LOCAL_COPY = Path("/tmp/openpom-check/openpom/data/curated_datasets/curated_GS_LF_merged_4983.csv")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(path: Path) -> dict:
    import pandas as pd

    df = pd.read_csv(path, nrows=0)
    n_labels = len(df.columns) - 2
    with open(path) as f:
        rows = sum(1 for _ in f) - 1
    assert rows == EXPECTED_ROWS, f"Expected {EXPECTED_ROWS} rows, got {rows}"
    assert n_labels == 138, f"Expected 138 labels, got {n_labels}"
    digest = sha256(path)
    logger.info("Verified: %d rows, 138 labels, sha256=%s", rows, digest)
    return {"rows": rows, "labels": n_labels, "sha256": digest, "matches_expected_sha256": digest == DATASET_SHA256}


def main() -> dict:
    RAW_DATA.parent.mkdir(parents=True, exist_ok=True)
    if LOCAL_COPY.exists():
        logger.info("Using verified local copy %s", LOCAL_COPY)
        shutil.copyfile(LOCAL_COPY, RAW_DATA)
    elif RAW_DATA.exists():
        logger.info("Local copy absent; using existing %s", RAW_DATA)
    else:
        logger.info("Downloading %s", DATASET_RAW_URL)
        urllib.request.urlretrieve(DATASET_RAW_URL, RAW_DATA)
    result = verify(RAW_DATA)
    if not result["matches_expected_sha256"]:
        logger.warning("SHA256 differs from Phase-1 value %s — file still passes row/label checks; record the new hash.", DATASET_SHA256)
    return result


if __name__ == "__main__":
    print(main())
