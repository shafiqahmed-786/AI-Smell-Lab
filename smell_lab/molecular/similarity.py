"""Tanimoto similarity search over the OpenPOM reference set (built-in circular fingerprints)."""
from __future__ import annotations

import numpy as np

from smell_lab import config as C
from smell_lab.chem.minimol import circular_fingerprint, parse_smiles
from smell_lab.molecular.featurize import N_BITS, RADIUS, load_or_build_features

CAVEAT = ("Structural similarity does not guarantee similar odor perception: small structural changes (e.g. "
          "stereochemistry, chain length) can change smell, and different structures can smell alike.")


def tanimoto_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    A, B = A.astype(np.float32), B.astype(np.float32)
    inter = A @ B.T
    union = A.sum(1)[:, None] + B.sum(1)[None, :] - inter
    return np.divide(inter, union, out=np.zeros_like(inter), where=union > 0)


class SimilarityIndex:
    def __init__(self, bits: np.ndarray, smiles: list[str], Y: np.ndarray, labels: list[str]):
        self.bits, self.smiles, self.Y, self.labels = bits, smiles, Y, labels

    @classmethod
    def from_dataset(cls) -> "SimilarityIndex":
        fb, smiles, Y, labels = load_or_build_features(C.RAW_CSV, C.PROCESSED_DIR)
        return cls(fb.bits, smiles, Y, labels)

    def search(self, smiles: str, k: int = 10, exclude_exact: bool = False) -> list[dict]:
        q, _ = circular_fingerprint(parse_smiles(smiles), RADIUS, N_BITS)
        sims = tanimoto_matrix(q[None, :], self.bits)[0]
        order = np.argsort(-sims, kind="stable")
        out = []
        for i in order:
            if exclude_exact and sims[i] >= 0.9999:
                continue
            m = parse_smiles(self.smiles[i])
            out.append({"smiles": self.smiles[i], "tanimoto": float(sims[i]), "formula": m.formula(),
                        "mol_weight": round(m.mol_weight(), 2),
                        "odor_annotations": [self.labels[j] for j in np.where(self.Y[i] == 1)[0]]})
            if len(out) >= k:
                break
        return out
