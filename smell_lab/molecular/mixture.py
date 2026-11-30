"""Mixture Lab helpers: normalisation, odor prediction sweeps and simulated sensor readings."""
from __future__ import annotations

import numpy as np

from smell_lab.enose.compounds import sensor_features
from smell_lab.enose.simulator import RANDOMIZED, SimConfig, simulate_recipe
from smell_lab.molecular.predict import SmellPredictor

WEIGHT_NOTE = "Mixture weights are model inputs (relative contributions), NOT validated real-world concentrations."


def normalise(weights: list[float]) -> np.ndarray:
    w = np.array([max(float(x), 0.0) for x in weights])
    if w.sum() <= 0:
        raise ValueError("at least one positive weight is required")
    return w / w.sum()


def simulate_mixture_readings(smiles: list[str], weights: list[float], n: int = 20, seed: int = 0,
                              cfg: SimConfig = RANDOMIZED) -> tuple[np.ndarray, np.ndarray]:
    """Returns (X (n,8), humidity_measured (n,)) from the SIMULATED e-nose."""
    feats = np.array([sensor_features(s) for s in smiles])
    X, meta = simulate_recipe(feats, normalise(weights), n, np.random.default_rng(seed), cfg)
    return X, meta["humidity_measured"]


def ratio_sweep(predictor: SmellPredictor, a: str, b: str, steps: int = 9, top_k: int = 5) -> list[dict]:
    """How the predicted profile changes as weight moves from molecule a (1.0) to b (1.0)."""
    out = []
    for t in np.linspace(0, 1, steps):
        res = predictor.predict_mixture([(a, 1 - t), (b, t)]) if 0 < t < 1 else None
        if res is None:
            p = predictor.predict(a if t == 0 else b)
            top = p.top(predictor.labels, top_k)
        else:
            top = res["top"][:top_k]
        out.append({"weight_b": float(t), "top": top})
    return out
