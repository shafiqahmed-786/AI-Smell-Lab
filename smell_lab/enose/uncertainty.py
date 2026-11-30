"""Novelty detection + abstention ("Unknown / Insufficient confidence") for the e-nose.

Thresholds are derived from VALIDATION in-distribution data only (quantile rules); the
test scenarios never influence them.  Confidence = classifier max-probability, which is a
model confidence score, not a calibrated probability.
"""
from __future__ import annotations

import numpy as np
from sklearn.covariance import LedoitWolf

UNKNOWN = "Unknown / Insufficient confidence"


class NoveltyDetector:
    """Min over classes of squared Mahalanobis distance, with one shrinkage-pooled covariance."""

    def fit(self, X: np.ndarray, y: np.ndarray) -> "NoveltyDetector":
        self.classes_ = sorted(set(y.tolist()))
        self.means_ = np.array([X[y == c].mean(0) for c in self.classes_])
        resid = np.vstack([X[y == c] - X[y == c].mean(0) for c in self.classes_])
        self.prec_ = LedoitWolf().fit(resid).precision_
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        d = X[:, None, :] - self.means_[None, :, :]
        m = np.einsum("nkf,fg,nkg->nk", d, self.prec_, d)
        return m.min(1)


class AbstentionRule:
    """Reject when confidence < tau_conf OR novelty > tau_nov.

    ``target_frr`` is the in-distribution validation false-rejection budget, split evenly
    between the two criteria.
    """

    def __init__(self, target_frr: float = 0.05):
        self.target_frr = target_frr

    def fit(self, conf_val: np.ndarray, nov_val: np.ndarray) -> "AbstentionRule":
        half = self.target_frr / 2.0
        self.tau_conf = float(np.quantile(conf_val, half))
        self.tau_nov = float(np.quantile(nov_val, 1.0 - half))
        return self

    def reject(self, conf: np.ndarray, nov: np.ndarray) -> np.ndarray:
        return (conf < self.tau_conf) | (nov > self.tau_nov)

    def to_dict(self) -> dict:
        return {"target_frr_on_validation": self.target_frr, "tau_conf": self.tau_conf, "tau_nov": self.tau_nov}
