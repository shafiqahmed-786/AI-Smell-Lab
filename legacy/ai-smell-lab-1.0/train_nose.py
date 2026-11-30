"""Train the electronic-nose Random Forest on simulated sniffs."""
from __future__ import annotations

import json
import logging

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import train_test_split

from config import (
    N_SNIFFS_PER_CLASS,
    NOSE_METADATA,
    NOSE_MODEL,
    RANDOM_SEED,
    SAMPLE_LABELS,
    SAMPLES_JSON,
    SIMULATOR_VERSION,
)
from sensor import readings_to_vector, sensor_feature_names, simulate_sniff

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def load_samples() -> list[dict]:
    return json.loads(SAMPLES_JSON.read_text())["samples"]


def main() -> dict:
    samples = load_samples()
    rng = np.random.default_rng(RANDOM_SEED)
    X, y = [], []
    for sample in samples:
        for i in range(N_SNIFFS_PER_CLASS):
            seed = int(rng.integers(0, 2**31 - 1))
            reading = simulate_sniff(sample["molecules"], seed=seed)
            X.append(readings_to_vector(reading))
            y.append(sample["name"])
    X = np.array(X)
    y = np.array(y)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_SEED, stratify=y
    )
    clf = RandomForestClassifier(n_estimators=300, random_state=RANDOM_SEED, n_jobs=-1)
    clf.fit(X_train, y_train)
    pred = clf.predict(X_test)
    cm = confusion_matrix(y_test, pred, labels=SAMPLE_LABELS)
    metrics = {
        "model": "RandomForestClassifier(n_estimators=300)",
        "n_total_sniffs": int(len(X)),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "sniffs_per_class": N_SNIFFS_PER_CLASS,
        "accuracy": round(float(accuracy_score(y_test, pred)), 4),
        "macro_f1": round(float(f1_score(y_test, pred, average="macro")), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_test, pred)), 4),
        "confusion_matrix": cm.tolist(),
        "confusion_matrix_labels": SAMPLE_LABELS,
        "per_class_report": classification_report(y_test, pred, labels=SAMPLE_LABELS, output_dict=True, zero_division=0),
        "feature_order": sensor_feature_names(),
        "labels": SAMPLE_LABELS,
        "training_seed": RANDOM_SEED,
        "simulator_version": SIMULATOR_VERSION,
        "note": "Synthetic evaluation only — measures performance inside the simulated "
                "environment, NOT real-world sensor accuracy.",
    }
    logger.info("Accuracy=%.4f macroF1=%.4f", metrics["accuracy"], metrics["macro_f1"])
    NOSE_MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(clf, NOSE_MODEL)
    NOSE_METADATA.write_text(json.dumps(metrics, indent=2))
    logger.info("Saved %s", NOSE_MODEL)
    return metrics


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
