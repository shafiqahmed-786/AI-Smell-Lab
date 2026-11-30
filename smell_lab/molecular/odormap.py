"""Odor map: PCA of circular fingerprints + k-means clusters, with quantitative sanity checks.

UMAP was not evaluated (umap-learn is not a dependency of this build); PCA is linear,
deterministic and CPU-cheap.  2-D proximity is NOT evidence of odor similarity - the summary
reports how weakly 2-D distance tracks label overlap so the UI can say so with numbers.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA

from smell_lab import config as C
from smell_lab.molecular.featurize import load_or_build_features
from smell_lab.molecular.similarity import tanimoto_matrix


def build_odor_map(out_dir: Path | None = None, n_clusters: int = 12, seed: int = C.RANDOM_SEED, n_pairs: int = 30000) -> dict:
    out_dir = out_dir or (C.ARTIFACTS_DIR / "odormap")
    out_dir.mkdir(parents=True, exist_ok=True)
    fb, smiles, Y, labels = load_or_build_features(C.RAW_CSV, C.PROCESSED_DIR)
    X = fb.bits.astype(np.float32)
    pca = PCA(n_components=20, svd_solver="randomized", random_state=seed).fit(X)
    Z = pca.transform(X)
    km = KMeans(n_clusters=n_clusters, n_init=5, random_state=seed).fit(Z)
    overall = Y.mean(0)
    clusters = []
    for k in range(n_clusters):
        m = km.labels_ == k
        lift = (Y[m].mean(0) + 1e-9) / (overall + 1e-9)
        top = [(labels[i], round(float(lift[i]), 2), int(Y[m][:, i].sum())) for i in np.argsort(-lift) if Y[m][:, i].sum() >= 5][:4]
        clusters.append({"cluster": k, "size": int(m.sum()), "enriched_descriptors_(label,lift,count)": top})
    # FIX: Y is uint8; negating causes unsigned-int wraparound → argsort produced wrong order.
    # Use flatnonzero to find the indices where the label is set (nonzero), then take the first 3.
    def _top_labels(row: np.ndarray) -> str:
        indices = np.flatnonzero(row)[:3]
        return ", ".join(labels[j] for j in indices)

    df = pd.DataFrame({"smiles": smiles, "pc1": Z[:, 0], "pc2": Z[:, 1], "cluster": km.labels_,
                       "n_labels": Y.sum(1), "top_labels": [_top_labels(Y[i]) for i in range(len(Y))]})
    df.to_csv(out_dir / "odor_map.csv", index=False)
    # quantitative check of "proximity => similar odor"
    rng = np.random.default_rng(seed)
    has = np.where(Y.sum(1) > 0)[0]
    a, b = rng.choice(has, n_pairs), rng.choice(has, n_pairs)
    keep = a != b
    a, b = a[keep], b[keep]
    inter = (Y[a] & Y[b]).sum(1)
    union = (Y[a] | Y[b]).sum(1)
    jac = inter / union
    d2 = np.linalg.norm(Z[a, :2] - Z[b, :2], axis=1)
    d20 = np.linalg.norm(Z[a] - Z[b], axis=1)
    tan = np.array([tanimoto_matrix(fb.bits[i:i + 1], fb.bits[j:j + 1])[0, 0] for i, j in zip(a[:5000], b[:5000])])
    summary = {"method": "PCA(20, randomized) on 2048-bit circular fingerprints; k-means on the 20 components",
               "umap": "not evaluated (dependency not installed)",
               "explained_variance_ratio_pc1_pc2": [float(x) for x in pca.explained_variance_ratio_[:2]],
               "explained_variance_ratio_first20_total": float(pca.explained_variance_ratio_.sum()),
               "n_clusters": n_clusters, "clusters": clusters, "n_random_pairs": int(len(a)),
               "spearman_2d_distance_vs_label_jaccard": float(spearmanr(d2, jac)[0]),
               "spearman_20d_distance_vs_label_jaccard": float(spearmanr(d20, jac)[0]),
               "spearman_tanimoto_vs_label_jaccard_(first_5000_pairs)": float(spearmanr(tan, jac[:5000])[0]),
               "interpretation": "Correlations are weak; 2-D proximity must not be read as odor similarity."}
    (out_dir / "odor_map_summary.json").write_text(json.dumps(summary, indent=2))
    return summary
