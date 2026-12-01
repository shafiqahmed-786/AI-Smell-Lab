"""Complete multi-label evaluation: ranking, thresholded, top-k retrieval, bootstrap CIs.

Undefined metrics are reported as NaN with an explicit ``status`` - never dropped
silently.  Macro averages are taken over *eligible* labels and the number of
eligible/undefined labels is always returned next to the headline numbers.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import rankdata


def auc_per_label(Y: np.ndarray, S: np.ndarray) -> np.ndarray:
    n = Y.shape[0]
    ranks = rankdata(S, axis=0)
    npos = Y.sum(0).astype(float)
    nneg = n - npos
    with np.errstate(invalid="ignore", divide="ignore"):
        auc = (np.where(Y == 1, ranks, 0).sum(0) - npos * (npos + 1) / 2) / (npos * nneg)
    auc[(npos == 0) | (nneg == 0)] = np.nan
    return auc


def ap_1d(y: np.ndarray, s: np.ndarray) -> float:
    """Average precision with proper tie handling (equals sklearn.average_precision_score)."""
    npos = int(y.sum())
    if npos == 0:
        return float("nan")
    order = np.argsort(-s, kind="stable")
    ys, ss = y[order], s[order]
    tp = np.cumsum(ys)
    last = np.r_[ss[1:] != ss[:-1], True]
    tps = tp[last]
    ranks = (np.arange(1, len(ys) + 1))[last]
    precision = tps / ranks
    recall = tps / npos
    return float(np.sum(np.diff(np.r_[0.0, recall]) * precision))


def ap_per_label(Y: np.ndarray, S: np.ndarray) -> np.ndarray:
    return np.array([ap_1d(Y[:, l], S[:, l]) for l in range(Y.shape[1])])


def ranking_summary(Y: np.ndarray, S: np.ndarray) -> dict:
    auc, ap = auc_per_label(Y, S), ap_per_label(Y, S)
    yf, sf = Y.ravel(), S.ravel()
    micro_auc = float(auc_per_label(yf[:, None], sf[:, None])[0])
    return {
        "roc_auc_macro": float(np.nanmean(auc)), "roc_auc_micro": micro_auc,
        "ap_macro": float(np.nanmean(ap)), "ap_micro": ap_1d(yf, sf),
        "n_labels": int(Y.shape[1]),
        "n_labels_roc_auc_defined": int(np.isfinite(auc).sum()),
        "n_labels_ap_defined": int(np.isfinite(ap).sum()),
        "undefined_roc_auc_labels": [int(i) for i in np.where(~np.isfinite(auc))[0]],
        "undefined_ap_labels": [int(i) for i in np.where(~np.isfinite(ap))[0]],
        "prevalence_micro": float(Y.mean()),
    }


def per_label_table(Y: np.ndarray, S: np.ndarray, labels: list[str]) -> list[dict]:
    auc, ap = auc_per_label(Y, S), ap_per_label(Y, S)
    rows = []
    for l, name in enumerate(labels):
        pos = int(Y[:, l].sum())
        neg = int(len(Y) - pos)
        status = "ok" if pos and neg else ("undefined: no positives in this split" if not pos
                                           else "undefined: no negatives in this split")
        rows.append({"label": name, "support_pos": pos, "support_neg": neg, "roc_auc": None if np.isnan(auc[l]) else float(auc[l]),
                     "average_precision": None if np.isnan(ap[l]) else float(ap[l]), "status": status})
    return rows


def threshold_metrics(Y: np.ndarray, P: np.ndarray) -> dict:
    """P: binary predictions.  Macro averages are over labels with >=1 true positive."""
    tp = (P * Y).sum(0).astype(float)
    fp = (P * (1 - Y)).sum(0).astype(float)
    fn = ((1 - P) * Y).sum(0).astype(float)
    tn = ((1 - P) * (1 - Y)).sum(0).astype(float)

    def prf(tp_, fp_, fn_):
        p = np.divide(tp_, tp_ + fp_, out=np.zeros_like(tp_), where=(tp_ + fp_) > 0)
        r = np.divide(tp_, tp_ + fn_, out=np.zeros_like(tp_), where=(tp_ + fn_) > 0)
        f = np.divide(2 * p * r, p + r, out=np.zeros_like(p), where=(p + r) > 0)
        return p, r, f

    p, r, f = prf(tp, fp, fn)
    eligible = (tp + fn) > 0
    mp, mr, mf = prf(np.array([tp.sum()]), np.array([fp.sum()]), np.array([fn.sum()]))
    return {
        "precision_macro": float(p[eligible].mean()), "recall_macro": float(r[eligible].mean()),
        "f1_macro": float(f[eligible].mean()),
        "precision_micro": float(mp[0]), "recall_micro": float(mr[0]), "f1_micro": float(mf[0]),
        "confusion_totals": {"tp": int(tp.sum()), "fp": int(fp.sum()), "fn": int(fn.sum()), "tn": int(tn.sum())},
        "n_labels_never_predicted": int(((tp + fp) == 0).sum()),
        "per_label": {"tp": tp.astype(int).tolist(), "fp": fp.astype(int).tolist(),
                      "fn": fn.astype(int).tolist(), "tn": tn.astype(int).tolist()},
    }


def pick_global_threshold(Y_val: np.ndarray, S_val: np.ndarray) -> float:
    """Global threshold maximising micro-F1 on VALIDATION data (never test)."""
    qs = np.unique(np.quantile(S_val, np.linspace(0.85, 0.9995, 80)))
    best, best_f = float(qs[0]), -1.0
    for t in qs:
        f = threshold_metrics(Y_val, (S_val >= t).astype(int))["f1_micro"]
        if f > best_f:
            best, best_f = float(t), f
    return best


def topk_retrieval(Y: np.ndarray, S: np.ndarray, ks=(1, 3, 5, 10)) -> dict:
    keep = Y.sum(1) > 0
    Yk, Sk = Y[keep], S[keep]
    order = np.argsort(-Sk, axis=1, kind="stable")
    ranked = np.take_along_axis(Yk, order, axis=1)
    out: dict = {"n_molecules_with_labels": int(keep.sum())}
    ntrue = Yk.sum(1)
    for k in ks:
        hits = ranked[:, :k].sum(1)
        out[f"hit@{k}"] = float((hits > 0).mean())
        out[f"precision@{k}"] = float((hits / k).mean())
        out[f"recall@{k}"] = float((hits / ntrue).mean())
    first = np.argmax(ranked > 0, axis=1) + 1
    out["mrr_first_true_label"] = float((1.0 / first).mean())
    return out


def half_sample_ci(Y: np.ndarray, S: np.ndarray, B: int = 200, seed: int = 0, z: float = 1.959964) -> dict:
    """95% interval = point estimate +- z * sd over B random HALF-samples (without replacement) of the test molecules.

    This is the delete-d jackknife with d = n/2 (variance of the full-sample statistic ~ sd of half-sample
    statistics when m = n - m).  The ordinary bootstrap was tried first and rejected: it resamples WITH replacement,
    duplicating molecules, which biases average precision upward so strongly that the whole bootstrap
    distribution lay above the point estimate for several configurations (degenerate intervals).
    Like any molecule-level resampling it ignores scaffold clustering of the test set.
    """
    rng = np.random.default_rng(seed)
    n = len(Y)
    keys = ("roc_auc_macro", "roc_auc_micro", "ap_macro", "ap_micro")
    point = ranking_summary(Y, S)
    vals: dict[str, list[float]] = {k: [] for k in keys}
    for _ in range(B):
        idx = rng.choice(n, n // 2, replace=False)
        r = ranking_summary(Y[idx], S[idx])
        for k in keys:
            vals[k].append(r[k])
    out = {}
    for k, v in vals.items():
        sd = float(np.nanstd(np.array(v, dtype=float), ddof=1))
        out[k] = {"low": max(point[k] - z * sd, 0.0), "high": min(point[k] + z * sd, 1.0), "sd": sd, "B": B,
                  "method": "half-sample (delete-d jackknife, d=n/2) normal interval"}
    return out
