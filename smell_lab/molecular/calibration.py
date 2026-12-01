"""Platt calibration (per label, pooled fallback for rare labels) and calibration metrics."""
from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.linear_model import LogisticRegression

ECE_EDGES_NONUNIFORM = np.array([0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0000001])
ECE_EDGES_UNIFORM = np.linspace(0, 1.0000001, 11)


def _platt_fit(s: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    clf = LogisticRegression(C=100.0, solver="lbfgs", max_iter=500)
    clf.fit(s.reshape(-1, 1), y)
    return float(clf.coef_[0, 0]), float(clf.intercept_[0])


class PlattCalibrator:
    """sigmoid(a_l * score + b_l); labels with < min_pos validation positives use a pooled fit."""

    def __init__(self, min_pos: int = 10):
        self.min_pos = min_pos
        self.a: np.ndarray | None = None
        self.b: np.ndarray | None = None
        self.mode: list[str] = []

    def fit(self, S_val: np.ndarray, Y_val: np.ndarray) -> PlattCalibrator:
        L = S_val.shape[1]
        pa, pb = _platt_fit(S_val.ravel(), Y_val.ravel())
        self.a, self.b, self.mode = np.full(L, pa), np.full(L, pb), ["pooled"] * L
        for l in range(L):
            pos = int(Y_val[:, l].sum())
            if pos >= self.min_pos and len(Y_val) - pos >= self.min_pos and np.ptp(S_val[:, l]) > 0:
                self.a[l], self.b[l] = _platt_fit(S_val[:, l], Y_val[:, l])
                self.mode[l] = "per_label"
        return self

    def transform(self, S: np.ndarray) -> np.ndarray:
        assert self.a is not None and self.b is not None
        z = np.clip(S * self.a + self.b, -30, 30)
        return 1.0 / (1.0 + np.exp(-z))

    def to_dict(self) -> dict:
        return {"min_pos": self.min_pos, "n_per_label": self.mode.count("per_label"),
                "n_pooled": self.mode.count("pooled")}


def sigmoid_scores(S: np.ndarray) -> np.ndarray:
    """What the v1 app displayed: sigmoid of the raw decision score (NOT calibrated)."""
    return 1.0 / (1.0 + np.exp(-np.clip(S, -30, 30)))


def _ece(y: np.ndarray, p: np.ndarray, edges: np.ndarray) -> float:
    idx = np.digitize(p, edges[1:-1])
    tot, n = 0.0, len(p)
    for b in range(len(edges) - 1):
        m = idx == b
        if m.any():
            tot += m.sum() / n * abs(p[m].mean() - y[m].mean())
    return float(tot)


def calibration_report(Y: np.ndarray, P: np.ndarray, train_prevalence: np.ndarray | None = None) -> dict:
    yf, pf = Y.ravel().astype(float), P.ravel()
    brier_micro = float(np.mean((pf - yf) ** 2))
    brier_label = np.mean((P - Y) ** 2, axis=0)
    out: dict[str, Any] = {
        "brier_micro": brier_micro, "brier_macro": float(brier_label.mean()),
        "ece_uniform_10bins": _ece(yf, pf, ECE_EDGES_UNIFORM),
        "ece_nonuniform_9bins": _ece(yf, pf, ECE_EDGES_NONUNIFORM),
        "mean_predicted": float(pf.mean()), "observed_rate": float(yf.mean()),
    }
    if train_prevalence is not None:
        ref = float(np.mean((train_prevalence[None, :] - Y) ** 2))
        out["brier_reference_train_prevalence"] = ref
        out["brier_skill_vs_prevalence"] = float(1 - brier_micro / ref)
    idx = np.digitize(pf, ECE_EDGES_NONUNIFORM[1:-1])
    rel_bins = []
    for b in range(len(ECE_EDGES_NONUNIFORM) - 1):
        m = idx == b
        if m.any():
            rel_bins.append({"bin": f"[{ECE_EDGES_NONUNIFORM[b]:.2f},{min(ECE_EDGES_NONUNIFORM[b+1], 1.0):.2f})",
                             "n": int(m.sum()), "mean_predicted": float(pf[m].mean()), "observed_rate": float(yf[m].mean())})
    out["reliability_nonuniform"] = rel_bins
    return out
