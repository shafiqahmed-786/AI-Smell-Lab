"""Preprocess the OpenPOM dataset: RDKit validation, canonical dedupe, label checks."""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import (
    DATA_QUALITY_REPORT,
    EXPECTED_LABELS,
    METADATA_JSON,
    PROCESSED_CSV,
    PROCESSED_DIR,
    RAW_DATA,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main() -> dict:
    from rdkit import Chem

    df = pd.read_csv(RAW_DATA)
    original = len(df)
    label_cols = [c for c in df.columns if c not in ("nonStereoSMILES", "descriptors")]
    assert len(label_cols) == EXPECTED_LABELS, f"Expected 138 labels, got {len(label_cols)}"
    valid, invalid = [], []
    canonical = []
    for s in df["nonStereoSMILES"].astype(str):
        mol = Chem.MolFromSmiles(s)
        if mol is None:
            invalid.append(s)
            canonical.append(None)
        else:
            valid.append(s)
            canonical.append(Chem.MolToSmiles(mol))
    df["canonical_smiles"] = canonical
    df_valid = df[df["canonical_smiles"].notna()].copy()
    n_invalid = original - len(df_valid)
    before_dedupe = len(df_valid)
    df_valid = df_valid.drop_duplicates(subset=["canonical_smiles"]).reset_index(drop=True)
    n_dupes = before_dedupe - len(df_valid)
    # Label validation: all binary, no NaNs in label cols
    label_values = df_valid[label_cols].to_numpy()
    n_missing_labels = int(pd.isna(df_valid[label_cols]).sum().sum())
    assert set(pd.unique(label_values.ravel()).tolist()) <= {0, 1}, "Labels must be binary 0/1"
    freq = {c: int(df_valid[c].sum()) for c in label_cols}
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df_valid.to_csv(PROCESSED_CSV, index=False)
    report = {
        "original_molecules": int(original),
        "valid_molecules": int(len(df_valid)),
        "invalid_molecules": int(n_invalid),
        "duplicate_structures_removed": int(n_dupes),
        "n_odor_descriptors": len(label_cols),
        "missing_label_values": n_missing_labels,
        "label_frequencies": freq,
        "train_val_test_note": "Split is performed in train_smell_model.py (85/15 train/test, seed 42, deduplicated canonical SMILES — no leakage).",
        "processed_file": str(PROCESSED_CSV),
    }
    DATA_QUALITY_REPORT.write_text(json.dumps(report, indent=2))
    metadata = {
        "dataset": "curated_GS_LF_merged_4983.csv",
        "source": "OpenPOM (BioMachineLearning/openpom)",
        "paper": "Lee et al., Science 2023, DOI 10.1126/science.ade4401",
        "license_note": "See OpenPOM repository LICENSE; dataset curated from GoodScents/Leffingwell sources — see docs/DATASET.md.",
        "rows_original": int(original),
        "rows_cleaned": int(len(df_valid)),
        "n_labels": len(label_cols),
        "labels": label_cols,
    }
    METADATA_JSON.write_text(json.dumps(metadata, indent=2))
    logger.info("Cleaned: %d valid, %d invalid, %d dupes removed", len(df_valid), n_invalid, n_dupes)
    return report


if __name__ == "__main__":
    print(json.dumps(main(), indent=2)[:2000])
