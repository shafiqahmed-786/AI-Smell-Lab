"""Featurisation contract shared by training, inference, similarity and the UI.

A trained model records ``featurizer`` (backend name+version) and ``feature_set``;
inference refuses to run a model with a different back-end than it was trained on.
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from smell_lab.chem.descriptors import CORE_NAMES, EXT_NAMES, descriptor_vector
from smell_lab.chem.minimol import SmilesError, circular_fingerprint, graph_hash, parse_smiles, scaffold_key

log = logging.getLogger(__name__)
BUILTIN_NAME = "builtin-ecfp4-2048"
BUILTIN_VERSION = "1.0.0"
FEATURE_SETS = ("fp", "fp+core", "fp+ext")
N_BITS = 2048
RADIUS = 2


@dataclass
class FeatureBlock:
    bits: np.ndarray          # (N, 2048) uint8
    desc: np.ndarray          # (N, len(EXT_NAMES)) float32
    desc_names: list[str]
    scaffold_keys: list[str]
    graph_hashes: list[str]
    valid: np.ndarray         # (N,) bool


def featurize_smiles_list(smiles: list[str], acyclic_mode: str = "signature") -> FeatureBlock:
    n = len(smiles)
    bits = np.zeros((n, N_BITS), dtype=np.uint8)
    desc = np.zeros((n, len(EXT_NAMES)), dtype=np.float32)
    keys, hashes, valid = [""] * n, [""] * n, np.zeros(n, dtype=bool)
    for i, s in enumerate(smiles):
        try:
            m = parse_smiles(s)
        except SmilesError:
            continue
        bits[i], _ = circular_fingerprint(m, RADIUS, N_BITS)
        desc[i] = descriptor_vector(m)
        keys[i], hashes[i], valid[i] = scaffold_key(m, acyclic_mode), graph_hash(m), True
    return FeatureBlock(bits, desc, list(EXT_NAMES), keys, hashes, valid)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_or_build_features(csv_path: Path, cache_dir: Path, smiles_col: str = "nonStereoSMILES"
                           ) -> tuple[FeatureBlock, list[str], np.ndarray, list[str]]:
    """Return (features, smiles, Y, labels).  Cached by dataset SHA256 + featurizer version."""
    import pandas as pd

    df = pd.read_csv(csv_path)
    label_cols = [c for c in df.columns if c not in (smiles_col, "descriptors")]
    smiles = df[smiles_col].tolist()
    Y = df[label_cols].to_numpy(dtype=np.uint8)
    stamp = f"{sha256_file(csv_path)[:16]}-{BUILTIN_NAME}-{BUILTIN_VERSION}"
    cache = cache_dir / f"features_{stamp}.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        meta = json.loads(str(z["meta"]))
        return (FeatureBlock(z["bits"], z["desc"], meta["desc_names"], meta["scaffold_keys"],
                             meta["graph_hashes"], z["valid"]), smiles, Y, label_cols)
    log.info("featurizing %d molecules with %s", len(smiles), BUILTIN_NAME)
    fb = featurize_smiles_list(smiles)
    cache_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(cache, bits=fb.bits, desc=fb.desc, valid=fb.valid, meta=json.dumps(
        {"desc_names": fb.desc_names, "scaffold_keys": fb.scaffold_keys, "graph_hashes": fb.graph_hashes}))
    return fb, smiles, Y, label_cols


class DescriptorScaler:
    """Standardise descriptor columns using TRAIN statistics only; clip outliers at +-5 sd."""

    def __init__(self, names: list[str]):
        self.names = names
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None

    def fit(self, desc: np.ndarray) -> DescriptorScaler:
        self.mean_ = desc.mean(axis=0)
        std = desc.std(axis=0)
        std[std < 1e-8] = 1.0
        self.std_ = std
        return self

    def transform(self, desc: np.ndarray) -> np.ndarray:
        assert self.mean_ is not None and self.std_ is not None, "scaler not fitted"
        return np.clip((desc - self.mean_) / self.std_, -5, 5).astype(np.float32)


def select_desc_columns(feature_set: str) -> list[int]:
    if feature_set == "fp":
        return []
    names = CORE_NAMES if feature_set == "fp+core" else EXT_NAMES
    return [EXT_NAMES.index(n) for n in names]


def assemble(bits: np.ndarray, desc: np.ndarray, feature_set: str, scaler: DescriptorScaler | None
             ) -> np.ndarray:
    cols = select_desc_columns(feature_set)
    if not cols:
        return bits.astype(np.float32)
    assert scaler is not None
    return np.hstack([bits.astype(np.float32), scaler.transform(desc)[:, cols]])


def feature_names(feature_set: str) -> list[str]:
    return [f"bit_{i}" for i in range(N_BITS)] + [EXT_NAMES[i] for i in select_desc_columns(feature_set)]
