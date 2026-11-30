"""Chemistry -> simulator inputs (built-in back-end, no RDKit needed).

Eight graph-derived, normalised features per compound.  v2 deliberately does not use
Crippen logP / Ertl TPSA (which v1 used and which need RDKit); the replacements are
documented proxies.  Feature definitions are part of the simulator version.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from smell_lab.chem.descriptors import extended_descriptors
from smell_lab.chem.minimol import parse_smiles

SENSOR_FEATURE_NAMES = ["volatility_proxy", "carbon_fraction", "polar_fraction", "oxygen_count",
                        "nitrogen_count", "sulfur_count", "aromatic_rings", "hbd_count"]


@lru_cache(maxsize=4096)
def sensor_features(smiles: str) -> tuple[float, ...]:
    m = parse_smiles(smiles)
    d = extended_descriptors(m)
    heavy = max(m.n_heavy, 1)
    v = [max(0.0, min(1.0, 1.0 - d["mol_wt"] / 500.0)), d["carbon_fraction"],
         min(1.0, (d["n_O"] + d["n_N"]) / heavy), min(d["n_O"] / 5.0, 1.0), min(d["n_N"] / 3.0, 1.0),
         min(d["n_S"] / 2.0, 1.0), min(d["n_aromatic_rings"] / 3.0, 1.0), min(d["hbd_approx"] / 3.0, 1.0)]
    return tuple(float(x) for x in v)


def feature_matrix(smiles_list: list[str]) -> np.ndarray:
    return np.array([sensor_features(s) for s in smiles_list], dtype=float)


def load_recipes(path: Path) -> dict[str, dict]:
    """{name: {"smiles": [...], "weights": np.ndarray(normalised), "features": (K,8)}} from samples.json."""
    out = {}
    for s in json.loads(Path(path).read_text())["samples"]:
        smi = [m["smiles"] for m in s["molecules"]]
        w = np.array([float(m.get("weight", 1.0)) for m in s["molecules"]], dtype=float)
        out[s["name"]] = {"smiles": smi, "names": [m["name"] for m in s["molecules"]],
                          "weights": w / w.sum(), "features": feature_matrix(smi)}
    return out


# Compounds that belong to none of the six smell classes (used ONLY for out-of-distribution tests).
OOD_COMPOUNDS = {
    "ethanol": "CCO", "acetone": "CC(C)=O", "ammonia": "N", "toluene": "Cc1ccccc1", "hexane": "CCCCCC",
    "acetic acid": "CC(=O)O", "chloroform": "ClC(Cl)Cl", "diethyl ether": "CCOCC", "cyclohexane": "C1CCCCC1",
    "dimethyl sulfide": "CSC", "ethyl acetate": "CCOC(C)=O", "pyridine": "c1ccncc1",
}
