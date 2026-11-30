"""Inference for the shipped molecular odor bundle (offline, CPU-only)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np

from smell_lab import config as C
from smell_lab.chem.descriptors import descriptor_vector
from smell_lab.chem.minimol import Mol, SmilesError, circular_fingerprint, parse_smiles
from smell_lab.molecular.featurize import BUILTIN_NAME, BUILTIN_VERSION, N_BITS, RADIUS, assemble


class ModelCompatibilityError(RuntimeError):
    pass


@dataclass
class Prediction:
    smiles: str
    valid: bool
    error: str = ""
    formula: str = ""
    mol_weight: float = 0.0
    values: np.ndarray | None = None          # (L,) Platt-mapped values in [0,1]
    raw_scores: np.ndarray | None = None
    value_kind: str = "model_score"

    def top(self, labels: list[str], k: int = 5) -> list[tuple[str, float]]:
        if self.values is None:
            return []
        idx = np.argsort(-self.values)[:k]
        return [(labels[i], float(self.values[i])) for i in idx]


class SmellPredictor:
    def __init__(self, bundle: dict):
        expected = f"{BUILTIN_NAME}@{BUILTIN_VERSION}"
        if bundle["featurizer"] != expected:
            raise ModelCompatibilityError(
                f"model was trained with featurizer {bundle['featurizer']!r} but this build provides {expected!r}; "
                "retrain (python -m smell_lab.cli train-molecular) - back-ends are never mixed silently")
        self.b = bundle
        self.labels: list[str] = bundle["labels"]
        self.meta: dict = bundle["meta"]
        self.threshold: float = bundle["threshold"]

    @classmethod
    def load(cls, path: Path | None = None) -> "SmellPredictor":
        path = path or (C.SMELL_MODEL_DIR / "bundle.joblib")
        if not Path(path).exists():
            raise FileNotFoundError(f"Molecular model not found at {path}. Run: python -m smell_lab.cli train-molecular")
        return cls(joblib.load(path))

    @property
    def value_kind(self) -> str:
        ok = self.meta["calibration"]["outputs_are_calibrated_probabilities"]
        return "calibrated_probability" if ok else "model_score"

    def featurize(self, smiles: str) -> tuple[Mol, np.ndarray, dict]:
        mol = parse_smiles(smiles)
        bits, info = circular_fingerprint(mol, RADIUS, N_BITS)
        x = assemble(bits[None, :], descriptor_vector(mol)[None, :], self.b["feature_set"], self.b["scaler"])
        return mol, x, info

    def predict(self, smiles: str) -> Prediction:
        try:
            mol, x, _ = self.featurize(smiles)
        except SmilesError as e:
            return Prediction(smiles, False, error=str(e))
        raw = self.b["model"].scores(x)
        return Prediction(smiles, True, formula=mol.formula(), mol_weight=mol.mol_weight(),
                          values=self.b["calibrator"].transform(raw)[0], raw_scores=raw[0], value_kind=self.value_kind)

    def predict_many(self, smiles: list[str]) -> list[Prediction]:
        return [self.predict(s) for s in smiles]

    def predict_mixture(self, components: list[tuple[str, float]]) -> dict:
        """Weighted mean of per-molecule values.  The weights are MODEL INPUTS, not validated concentrations."""
        w = np.array([max(float(x[1]), 0.0) for x in components])
        if w.sum() <= 0:
            raise ValueError("mixture weights must have a positive sum")
        w = w / w.sum()
        preds = [self.predict(s) for s, _ in components]
        bad = [p.smiles for p in preds if not p.valid]
        if bad:
            raise ValueError(f"invalid SMILES in mixture: {bad}")
        values = sum(wi * p.values for wi, p in zip(w, preds))
        order = np.argsort(-values)
        return {"weights": w.tolist(), "values": values, "top": [(self.labels[i], float(values[i])) for i in order[:10]],
                "value_kind": self.value_kind,
                "caveat": "Weighted-average of single-molecule predictions; real olfactory mixtures are non-linear and this is unvalidated."}
