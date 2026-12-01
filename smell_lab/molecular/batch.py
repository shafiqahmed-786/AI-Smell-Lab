"""Batch SMILES analysis: validation, prediction, ranking, CSV export, summary report."""
from __future__ import annotations

import io

import pandas as pd

from smell_lab import config as C
from smell_lab.molecular.predict import SmellPredictor


class BatchInputError(ValueError):
    pass


def read_smiles_csv(data: bytes, smiles_col: str | None = None) -> tuple[pd.DataFrame, str]:
    if len(data) > C.MAX_UPLOAD_BYTES:
        raise BatchInputError(f"file larger than {C.MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit")
    try:
        df = pd.read_csv(io.BytesIO(data))
    except Exception as e:
        raise BatchInputError(f"could not parse CSV: {e}") from e
    if df.empty:
        raise BatchInputError("CSV has no rows")
    if len(df) > C.MAX_BATCH_ROWS:
        raise BatchInputError(f"{len(df)} rows exceeds the {C.MAX_BATCH_ROWS}-row limit; split the file")
    col = smiles_col or next((c for c in df.columns if str(c).strip().lower() in ("smiles", "canonical_smiles", "nonstereosmiles")), None)
    if col is None or col not in df.columns:
        raise BatchInputError(f"no SMILES column found; columns are {list(df.columns)}")
    return df, col


def analyze(df: pd.DataFrame, smiles_col: str, predictor: SmellPredictor, top_k: int = 5,
            include_all_labels: bool = False) -> tuple[pd.DataFrame, dict]:
    rows = []
    cells = ["" if pd.isna(x) else str(x) for x in df[smiles_col]]     # NaN-safe across pandas versions
    for i, s in enumerate(cells):
        p = predictor.predict(s) if s.strip() else None
        row = {"row": i, "smiles": s, "valid": bool(p and p.valid), "error": "empty SMILES" if p is None else p.error}
        if p is not None and p.valid:
            row.update(formula=p.formula, mol_weight=round(p.mol_weight, 3))
            for r, (lab, v) in enumerate(p.top(predictor.labels, top_k), 1):
                row[f"top{r}_descriptor"], row[f"top{r}_{predictor.value_kind}"] = lab, round(v, 4)
            if include_all_labels:
                if p.values is None:
                    raise RuntimeError("valid prediction is missing label values")
                row.update({f"{lab}": round(float(v), 5) for lab, v in zip(predictor.labels, p.values)})
        rows.append(row)
    out = pd.DataFrame(rows)
    valid = out["valid"]
    top1 = out.loc[valid, "top1_descriptor"].value_counts().head(10).to_dict() if valid.any() else {}
    summary = {"n_rows": len(out), "n_valid": int(valid.sum()), "n_invalid": int((~valid).sum()),
               "invalid_rows": out.loc[~valid, ["row", "smiles", "error"]].head(50).to_dict("records"),
               "most_common_top1_descriptors": top1, "value_kind": predictor.value_kind,
               "model_version": predictor.meta["model_version"], "featurizer": predictor.meta["featurizer"],
               "note": "Predictions are model outputs for research exploration, not sensory-panel results."}
    return out, summary
