"""Random and group-aware (scaffold) splits with auditable reports.

Scaffold splitting follows the balanced-randomised scheme popularised by Chemprop:
scaffold groups larger than half a held-out partition go to train first, the rest
are shuffled and filled train -> val -> test.  Among ``n_trials`` seeded candidates
the split with the best LABEL COVERAGE is kept (labels only, never model scores),
so the choice cannot leak test performance.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np


@dataclass
class Split:
    strategy: str
    seed: int
    train: np.ndarray
    val: np.ndarray
    test: np.ndarray
    n_trials: int = 1
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, np.ndarray]:
        return {"train": self.train, "val": self.val, "test": self.test}


def random_split(n: int, fractions=(0.7, 0.15, 0.15), seed: int = 42) -> Split:
    rng = np.random.default_rng(seed)
    perm = rng.permutation(n)
    n_tr, n_va = int(round(fractions[0] * n)), int(round(fractions[1] * n))
    return Split("random", seed, np.sort(perm[:n_tr]), np.sort(perm[n_tr:n_tr + n_va]),
                 np.sort(perm[n_tr + n_va:]))


def _one_scaffold_split(groups: list[list[int]], n: int, fractions, rng) -> tuple[list[int], list[int], list[int]]:
    n_va, n_te = fractions[1] * n, fractions[2] * n
    big = [g for g in groups if len(g) > n_va / 2 or len(g) > n_te / 2]
    small = [g for g in groups if len(g) <= n_va / 2 and len(g) <= n_te / 2]
    rng.shuffle(small)
    train: list[int] = []
    val: list[int] = []
    test: list[int] = []
    for g in sorted(big, key=len, reverse=True):
        train += g
    n_tr_target = fractions[0] * n
    for g in small:
        if len(train) + len(g) <= n_tr_target:
            train += g
        elif len(val) + len(g) <= n_va:
            val += g
        elif len(test) + len(g) <= n_te + 1e-9:
            test += g
        elif len(val) < n_va:
            val += g
        else:
            test += g
    return train, val, test


def scaffold_split(group_keys: list[str], Y: np.ndarray, fractions=(0.7, 0.15, 0.15), seed: int = 42,
                   n_trials: int = 300, min_pos: tuple[int, int, int] = (5, 2, 2)) -> Split:
    n = len(group_keys)
    by_group: dict[str, list[int]] = defaultdict(list)
    for i, k in enumerate(group_keys):
        by_group[k].append(i)
    groups = list(by_group.values())
    best: tuple[list[int], list[int], list[int], int] | None = None
    best_score: tuple[int, float] | None = None
    for t in range(n_trials):
        rng = np.random.default_rng([seed, t])
        tr, va, te = _one_scaffold_split(groups, n, fractions, rng)
        if not va or not te:
            continue
        cover = sum(int(((Y[idx].sum(0) >= mp)).sum()) for idx, mp in ((tr, min_pos[0]), (va, min_pos[1]), (te, min_pos[2])))
        size_err = abs(len(tr) / n - fractions[0]) + abs(len(va) / n - fractions[1]) + abs(len(te) / n - fractions[2])
        score = (cover, -size_err)
        if best_score is None or score > best_score:
            best, best_score = (tr, va, te, t), score
    assert best is not None and best_score is not None, "scaffold split failed to produce a valid partition"
    tr, va, te, t = best
    return Split("scaffold", seed, np.sort(tr), np.sort(va), np.sort(te), n_trials,
                 [f"selected trial {t} of {n_trials}; label-coverage score {best_score[0]}"])


def split_report(split: Split, group_keys: list[str], Y: np.ndarray, labels: list[str],
                 graph_hashes: list[str] | None = None) -> dict:
    parts = split.as_dict()
    g = {k: set(group_keys[i] for i in idx) for k, idx in parts.items()}
    overlap = {"train&val": len(g["train"] & g["val"]), "train&test": len(g["train"] & g["test"]),
               "val&test": len(g["val"] & g["test"])}
    test_in_train = int(sum(group_keys[i] in g["train"] for i in parts["test"]))
    val_in_train = int(sum(group_keys[i] in g["train"] for i in parts["val"]))
    identical = None
    if graph_hashes is not None:
        train_h = {graph_hashes[i] for i in parts["train"]}
        identical = int(sum(graph_hashes[i] in train_h for i in parts["test"]))
    support = {k: Y[idx].sum(0).astype(int) for k, idx in parts.items()}
    cover = {k: int((v > 0).sum()) for k, v in support.items()}
    return {
        "strategy": split.strategy, "seed": split.seed, "n_trials": split.n_trials, "notes": split.notes,
        "n_train": len(parts["train"]), "n_val": len(parts["val"]), "n_test": len(parts["test"]),
        "n_groups": {k: len(v) for k, v in g.items()},
        "group_overlap_counts": overlap,
        "test_molecules_whose_group_is_in_train": test_in_train,
        "test_molecules_whose_group_is_in_train_fraction": round(test_in_train / max(len(parts["test"]), 1), 4),
        "val_molecules_whose_group_is_in_train": val_in_train,
        "test_molecules_with_identical_graph_in_train_(WL_hash)": identical,
        "label_coverage_labels_with_>=1_positive": cover,
        "labels_total": len(labels),
        "labels_with_zero_test_positives": [labels[i] for i in np.where(support["test"] == 0)[0]],
        "labels_with_zero_val_positives": [labels[i] for i in np.where(support["val"] == 0)[0]],
        "labels_with_zero_train_positives": [labels[i] for i in np.where(support["train"] == 0)[0]],
        "per_label_support": {labels[i]: {k: int(support[k][i]) for k in parts} for i in range(len(labels))},
    }
