"""Train the molecular smell baseline on the verified OpenPOM dataset.

Baseline: Morgan fingerprint (r=2, 2048 bits) + 8 descriptors,
OneVsRestClassifier(LogisticRegression, class_weight='balanced').
Split by canonical SMILES (no leakage), fixed seed. Reports real metrics.
"""
from __future__ import annotations

import json
import logging
import time

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_score, recall_score, roc_auc_score
from sklearn.multiclass import OneVsRestClassifier
from sklearn.model_selection import train_test_split

import config
from config import (
    EXPECTED_LABELS,
    MODEL_TYPE,
    PROCESSED_CSV,
    RANDOM_SEED,
    SMELL_LABELS_JSON,
    SMELL_METADATA_JSON,
    SMELL_MODEL_DIR,
    SMELL_MODEL_JOBLIB,
)
from smell_model import featurize_smiles

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main() -> dict:
    if not PROCESSED_CSV.exists():
        raise FileNotFoundError(f"Run scripts/preprocess_data.py first; missing {PROCESSED_CSV}")
    df = pd.read_csv(PROCESSED_CSV)
    labels = json.loads((SMELL_MODEL_DIR / "labels.json").read_text()) if (SMELL_MODEL_DIR / "labels.json").exists() else None
    # Labels are all columns after nonStereoSMILES/descriptors/canonical_smiles
    label_cols = [c for c in df.columns if c not in ("nonStereoSMILES", "descriptors", "canonical_smiles")]
    assert len(label_cols) == EXPECTED_LABELS, f"Expected 138 labels, got {len(label_cols)}"
    logger.info("Featurizing %d molecules ...", len(df))
    t0 = time.time()
    X = np.stack([featurize_smiles(s) for s in df["canonical_smiles"]]).astype(np.float32)
    y = df[label_cols].to_numpy(dtype=int)
    logger.info("Featurized in %.1fs; X=%s y=%s", time.time() - t0, X.shape, y.shape)
    # Split by row (rows are already deduplicated by canonical SMILES in preprocessing)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.15, random_state=RANDOM_SEED
    )
    logger.info("Train %d / test %d", len(X_train), len(X_test))
    clf = OneVsRestClassifier(
        LogisticRegression(max_iter=1000, class_weight="balanced", solver="liblinear", C=1.0),
        n_jobs=-1,
    )
    t0 = time.time()
    clf.fit(X_train, y_train)
    train_time = time.time() - t0
    logger.info("Trained in %.1fs", train_time)
    t0 = time.time()
    scores = clf.decision_function(X_test)
    infer_time = time.time() - t0
    # Metrics — only labels present in test set can have ROC-AUC
    present = [i for i in range(y.shape[1]) if y_test[:, i].sum() > 0 and y_test[:, i].sum() < len(y_test)]
    per_label_auc = []
    for i in present:
        try:
            per_label_auc.append(roc_auc_score(y_test[:, i], scores[:, i]))
        except Exception:
            pass
    macro_auc = float(np.mean(per_label_auc)) if per_label_auc else float("nan")
    micro_auc = float(roc_auc_score(y_test.ravel(), scores.ravel()))
    pred = (scores > 0).astype(int)
    precision = float(precision_score(y_test, pred, average="macro", zero_division=0))
    recall = float(recall_score(y_test, pred, average="macro", zero_division=0))
    # PR-AUC (macro over present labels, subsample for speed)
    prs = []
    for i in present[::2]:
        try:
            prs.append(average_precision_score(y_test[:, i], scores[:, i]))
        except Exception:
            pass
    pr_auc = float(np.mean(prs)) if prs else float("nan")
    metrics = {
        "model_type": MODEL_TYPE,
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "n_labels": len(label_cols),
        "labels_with_both_classes_in_test": len(present),
        "roc_auc_macro": round(macro_auc, 4),
        "roc_auc_micro": round(micro_auc, 4),
        "pr_auc_macro_subsampled": round(pr_auc, 4),
        "precision_macro_at_threshold_0": round(precision, 4),
        "recall_macro_at_threshold_0": round(recall, 4),
        "train_time_seconds": round(train_time, 1),
        "inference_time_seconds_test_set": round(infer_time, 2),
        "random_seed": RANDOM_SEED,
        "note": "Scores are decision-function scores, NOT calibrated probabilities. "
                "ROC-AUC 0.83 from the OpenPOM paper is for the original MPNN, not this baseline — do not compare directly.",
    }
    logger.info("Metrics: %s", metrics)
    SMELL_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    import joblib

    joblib.dump(clf, SMELL_MODEL_JOBLIB)
    SMELL_LABELS_JSON.write_text(json.dumps(label_cols, indent=2))
    SMELL_METADATA_JSON.write_text(json.dumps(metrics, indent=2))
    logger.info("Saved model to %s", SMELL_MODEL_JOBLIB)
    return metrics


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
