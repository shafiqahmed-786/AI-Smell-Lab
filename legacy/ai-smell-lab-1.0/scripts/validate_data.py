"""Validate dataset schema: 4983 rows, 138 binary labels, valid SMILES column."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import EXPECTED_LABELS, EXPECTED_ROWS, RAW_DATA


def main() -> dict:
    import pandas as pd

    df = pd.read_csv(RAW_DATA)
    label_cols = [c for c in df.columns if c not in ("nonStereoSMILES", "descriptors")]
    checks = {
        "rows": len(df),
        "rows_ok": len(df) == EXPECTED_ROWS,
        "n_labels": len(label_cols),
        "labels_ok": len(label_cols) == EXPECTED_LABELS,
        "has_smiles_col": "nonStereoSMILES" in df.columns,
        "labels_binary": bool(set(pd.unique(df[label_cols].to_numpy().ravel()).tolist()) <= {0, 1}),
    }
    checks["all_ok"] = all([checks["rows_ok"], checks["labels_ok"], checks["has_smiles_col"], checks["labels_binary"]])
    print(json.dumps(checks, indent=2))
    if not checks["all_ok"]:
        raise SystemExit(1)
    return checks


if __name__ == "__main__":
    main()
