"""CPU-friendly multi-label model zoo.  Every model exposes fit(X, Y) and scores(X) -> (n, L).

``scores`` are RAW ranking scores (decision values or vote/neighbour shares) - never
described as probabilities until a calibrator has been fitted and evaluated.
"""
from __future__ import annotations

import numpy as np
from joblib import Parallel, delayed
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression

NEG_INF_SCORE = -20.0


def _fit_one(X, y, C, class_weight, max_iter, seed):
    if y.min() == y.max():
        return None, float(NEG_INF_SCORE if y[0] == 0 else -NEG_INF_SCORE)
    clf = LogisticRegression(C=C, class_weight=class_weight, solver="liblinear", max_iter=max_iter,
                             random_state=seed)
    clf.fit(X, y)
    return clf, 0.0


class OvRLogistic:
    """One L2 logistic regression per label (liblinear).  ``class_weight='balanced'`` = v1 baseline."""

    kind = "linear"

    def __init__(self, C: float = 1.0, class_weight: str | None = "balanced", max_iter: int = 1000,
                 seed: int = 42, n_jobs: int = 1):
        self.C, self.class_weight, self.max_iter, self.seed, self.n_jobs = C, class_weight, max_iter, seed, n_jobs

    def fit(self, X: np.ndarray, Y: np.ndarray) -> "OvRLogistic":
        res = Parallel(n_jobs=self.n_jobs)(delayed(_fit_one)(X, Y[:, l], self.C, self.class_weight,
                                                             self.max_iter, self.seed) for l in range(Y.shape[1]))
        L, F = Y.shape[1], X.shape[1]
        self.coef_ = np.zeros((L, F), dtype=np.float32)
        self.intercept_ = np.zeros(L, dtype=np.float32)
        for l, (clf, const) in enumerate(res):
            if clf is None:
                self.intercept_[l] = const
            else:
                self.coef_[l] = clf.coef_[0]
                self.intercept_[l] = clf.intercept_[0]
        return self

    def scores(self, X: np.ndarray) -> np.ndarray:
        return X @ self.coef_.T + self.intercept_

    def params(self) -> dict:
        return {"C": self.C, "class_weight": self.class_weight, "solver": "liblinear", "max_iter": self.max_iter}


class _TreeMulti:
    kind = "trees"
    cls = None

    def __init__(self, n_estimators: int = 100, min_samples_leaf: int = 3, max_features="sqrt",
                 seed: int = 42, n_jobs: int = 1):
        self.kw = dict(n_estimators=n_estimators, min_samples_leaf=min_samples_leaf, max_features=max_features,
                       random_state=seed, n_jobs=n_jobs)

    def fit(self, X, Y):
        self.est = self.cls(**self.kw).fit(X, Y)
        self.L = Y.shape[1]
        return self

    def scores(self, X):
        proba = self.est.predict_proba(X)
        out = np.zeros((X.shape[0], self.L), dtype=np.float32)
        for l, p in enumerate(proba):
            classes = list(self.est.classes_[l])
            if 1 in classes:
                out[:, l] = p[:, classes.index(1)]
        return out

    def params(self):
        return {k: v for k, v in self.kw.items() if k != "n_jobs"}


class ExtraTreesMulti(_TreeMulti):
    cls = ExtraTreesClassifier


class RandomForestMulti(_TreeMulti):
    cls = RandomForestClassifier


class TanimotoKNN:
    """Similarity-weighted label voting over the k nearest TRAIN molecules (Tanimoto on bits)."""

    kind = "knn"

    def __init__(self, k: int = 15, power: float = 2.0, n_bits: int = 2048):
        self.k, self.power, self.n_bits = k, power, n_bits

    def fit(self, X, Y):
        self.B = (X[:, :self.n_bits] > 0).astype(np.float32)
        self.Y = Y.astype(np.float32)
        self.nb = self.B.sum(1)
        return self

    def scores(self, X):
        A = (X[:, :self.n_bits] > 0).astype(np.float32)
        inter = A @ self.B.T
        sim = inter / np.maximum(A.sum(1)[:, None] + self.nb[None, :] - inter, 1e-9)
        idx = np.argpartition(-sim, self.k, axis=1)[:, :self.k]
        w = np.take_along_axis(sim, idx, axis=1) ** self.power + 1e-9
        return np.einsum("nk,nkl->nl", w / w.sum(1, keepdims=True), self.Y[idx])

    def params(self):
        return {"k": self.k, "power": self.power}


def build_model(name: str, n_jobs: int = 1, seed: int = 42, **kw):
    if name == "lr_balanced":          # exact v1 baseline configuration
        return OvRLogistic(C=1.0, class_weight="balanced", seed=seed, n_jobs=n_jobs)
    if name == "lr_unweighted":
        return OvRLogistic(C=kw.get("C", 1.0), class_weight=None, seed=seed, n_jobs=n_jobs)
    if name == "extra_trees":
        return ExtraTreesMulti(n_estimators=kw.get("n_estimators", 100), seed=seed, n_jobs=n_jobs)
    if name == "random_forest":
        return RandomForestMulti(n_estimators=kw.get("n_estimators", 100), seed=seed, n_jobs=n_jobs)
    if name == "tanimoto_knn":
        return TanimotoKNN(k=kw.get("k", 15))
    raise KeyError(f"unknown model {name!r}")


MODEL_NAMES = ["lr_balanced", "lr_unweighted", "extra_trees", "random_forest", "tanimoto_knn"]
