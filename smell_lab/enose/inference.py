"""Load a trained e-nose bundle and classify readings with abstention (simulation mode)."""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np

from smell_lab import config as C
from smell_lab.enose.uncertainty import UNKNOWN


class NoseModel:
    def __init__(self, bundle: dict):
        self.b = bundle
        # class order MUST follow the estimator (sklearn sorts class names), not the recipe order
        self.classes = [str(c) for c in bundle["model"].classes_]

    @classmethod
    def load(cls, path: Path | None = None) -> "NoseModel":
        path = path or (C.NOSE_MODEL_DIR / "bundle.joblib")
        if not Path(path).exists():
            raise FileNotFoundError(f"E-nose bundle not found at {path}. Run: python -m smell_lab.cli train-enose")
        return cls(joblib.load(path))

    @property
    def meta(self) -> dict:
        return self.b["meta"]

    def _inputs(self, X: np.ndarray, humidity: np.ndarray | None) -> np.ndarray:
        if self.b["use_humidity"]:
            if humidity is None:
                raise ValueError("this model requires a humidity reading")
            return np.hstack([X, np.asarray(humidity).reshape(-1, 1) / 100.0])
        return X

    def predict(self, X: np.ndarray, humidity: np.ndarray | None = None) -> list[dict]:
        X = np.atleast_2d(np.asarray(X, dtype=float))
        if X.shape[1] != 8 or not np.isfinite(X).all():
            raise ValueError("expected finite readings with shape (n, 8)")
        Z = self._inputs(X, humidity)
        proba = self.b["model"].predict_proba(Z)
        conf = proba.max(1)
        nov = self.b["novelty"].score(X)
        rej = self.b["rule"].reject(conf, nov)
        out = []
        for i in range(len(X)):
            out.append({"forced_choice": self.classes[int(proba[i].argmax())], "confidence_score": float(conf[i]),
                        "novelty_score": float(nov[i]), "rejected": bool(rej[i]),
                        "prediction": UNKNOWN if rej[i] else self.classes[int(proba[i].argmax())],
                        "class_scores": {c: float(p) for c, p in zip(self.classes, proba[i])},
                        "note": "SIMULATION-trained; confidence is a model score, not a calibrated probability."})
        return out
