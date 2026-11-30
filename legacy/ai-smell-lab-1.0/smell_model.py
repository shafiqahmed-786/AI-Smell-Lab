"""Molecular smell prediction — OpenPOM-dataset-based baseline.

MODEL TYPE: Morgan fingerprint (radius 2, 2048 bits) + molecular descriptors,
OneVsRestClassifier(LogisticRegression). This is a CPU baseline trained on the
verified OpenPOM curated dataset. It is NOT the original OpenPOM MPNN
(graph neural network) — that model requires DeepChem/DGL/torch-CUDA and its
published checkpoint is only a Git LFS pointer in this environment.
See docs/LIMITATIONS.md. Raw scores are NOT calibrated probabilities.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from config import (
    FINGERPRINT_BITS,
    FINGERPRINT_RADIUS,
    MODEL_TYPE,
    SMELL_LABELS_JSON,
    SMELL_METADATA_JSON,
    SMELL_MODEL_JOBLIB,
)

logger = logging.getLogger(__name__)


def _morgan_fp(mol):
    """Morgan fingerprint via the non-deprecated generator API (RDKit >=2024)."""
    from rdkit.Chem.rdFingerprintGenerator import GetMorganGenerator

    return GetMorganGenerator(radius=FINGERPRINT_RADIUS, fpSize=FINGERPRINT_BITS).GetFingerprint(mol)
_MODEL = None
_LABELS: list[str] | None = None


def validate_smiles(smiles: str) -> tuple[bool, str | None]:
    """Return (is_valid, canonical_smiles_or_None)."""
    from rdkit import Chem

    if not smiles or not isinstance(smiles, str):
        return False, None
    mol = Chem.MolFromSmiles(smiles.strip())
    if mol is None:
        return False, None
    try:
        return True, Chem.MolToSmiles(mol)
    except Exception:
        return False, None


def calculate_molecular_features(smiles: str) -> dict[str, Any]:
    """RDKit descriptors + fingerprint bit count for one SMILES."""
    from rdkit import Chem
    from rdkit.Chem import Descriptors, rdMolDescriptors

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES: {smiles!r}")
    fp = _morgan_fp(mol)
    return {
        "smiles": smiles,
        "canonical_smiles": Chem.MolToSmiles(mol),
        "formula": rdMolDescriptors.CalcMolFormula(mol),
        "molecular_weight": float(Descriptors.MolWt(mol)),
        "logp": float(Descriptors.MolLogP(mol)),
        "tpsa": float(rdMolDescriptors.CalcTPSA(mol)),
        "num_atoms": int(mol.GetNumAtoms()),
        "num_heavy_atoms": int(mol.GetNumHeavyAtoms()),
        "num_heteroatoms": int(rdMolDescriptors.CalcNumHeteroatoms(mol)),
        "num_rotatable_bonds": int(rdMolDescriptors.CalcNumRotatableBonds(mol)),
        "num_aromatic_rings": int(rdMolDescriptors.CalcNumAromaticRings(mol)),
        "num_hbd": int(rdMolDescriptors.CalcNumHBD(mol)),
        "num_hba": int(rdMolDescriptors.CalcNumHBA(mol)),
        "fingerprint_bits_set": int(fp.GetNumOnBits()),
        "fingerprint_bits": FINGERPRINT_BITS,
    }


def featurize_smiles(smiles: str) -> np.ndarray:
    """2048-bit Morgan fingerprint + 8 scaled descriptors -> (2056,) float32."""
    from rdkit import Chem
    from rdkit.Chem import Descriptors, rdMolDescriptors
    from rdkit.DataStructs import ConvertToNumpyArray

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES: {smiles!r}")
    fp = _morgan_fp(mol)
    arr = np.zeros((FINGERPRINT_BITS,), dtype=np.float32)
    ConvertToNumpyArray(fp, arr)
    desc = np.array([
        Descriptors.MolWt(mol) / 500.0,
        Descriptors.MolLogP(mol) / 5.0,
        rdMolDescriptors.CalcTPSA(mol) / 150.0,
        rdMolDescriptors.CalcNumHeteroatoms(mol) / 10.0,
        rdMolDescriptors.CalcNumRotatableBonds(mol) / 15.0,
        rdMolDescriptors.CalcNumAromaticRings(mol) / 5.0,
        rdMolDescriptors.CalcNumHBD(mol) / 5.0,
        rdMolDescriptors.CalcNumHBA(mol) / 10.0,
    ], dtype=np.float32)
    return np.concatenate([arr, desc]).astype(np.float32)


def load_smell_model() -> tuple[Any, list[str]]:
    """Load trained baseline + label list (cached). Raises if not trained."""
    global _MODEL, _LABELS
    if _MODEL is not None and _LABELS is not None:
        return _MODEL, _LABELS
    if not SMELL_MODEL_JOBLIB.exists() or not SMELL_LABELS_JSON.exists():
        raise FileNotFoundError(
            f"Smell baseline not trained yet. Run: python train_smell_model.py "
            f"(looked for {SMELL_MODEL_JOBLIB})"
        )
    _MODEL = joblib.load(SMELL_MODEL_JOBLIB)
    _LABELS = json.loads(Path(SMELL_LABELS_JSON).read_text())
    return _MODEL, _LABELS


def model_info() -> dict[str, Any]:
    info: dict[str, Any] = {"model_type": MODEL_TYPE, "n_labels": 138}
    if SMELL_METADATA_JSON.exists():
        info.update(json.loads(Path(SMELL_METADATA_JSON).read_text()))
    return info


def predict_smell_descriptors(smiles: str) -> dict[str, float]:
    """Return {label: raw score} for all 138 labels. Scores are NOT calibrated probabilities."""
    model, labels = load_smell_model()
    x = featurize_smiles(smiles).reshape(1, -1)
    # LogisticRegression decision_function is the raw score; use it (not proba)
    # so output is honestly labelled as scores.
    try:
        scores = model.decision_function(x)[0]
    except AttributeError:
        scores = model.predict_proba(x)[0] if hasattr(model, "predict_proba") else model.predict(x)[0]
    scores = np.asarray(scores, dtype=float)
    # Map decision scores to 0..1 via sigmoid for display only; labelled "score", not probability.
    display = 1.0 / (1.0 + np.exp(-np.clip(scores, -20, 20)))
    return {label: float(v) for label, v in zip(labels, display)}


def predict_molecule_smell(smiles: str, top_k: int = 5) -> dict[str, Any]:
    valid, canonical = validate_smiles(smiles)
    if not valid:
        raise ValueError(f"Invalid SMILES: {smiles!r}")
    feats = calculate_molecular_features(canonical or smiles)
    preds = predict_smell_descriptors(canonical or smiles)
    top = get_top_descriptors(preds, top_k=top_k)
    return {
        "input_smiles": smiles,
        "validated_smiles": canonical,
        "formula": feats["formula"],
        "molecular_weight": feats["molecular_weight"],
        "logp": feats["logp"],
        "tpsa": feats["tpsa"],
        "features": feats,
        "top_descriptors": top,
        "predictions": preds,
        "n_labels": len(preds),
        "model_type": MODEL_TYPE,
        "score_note": "Scores are model scores (sigmoid of decision function), NOT calibrated probabilities.",
    }


def get_top_descriptors(predictions: dict[str, float], top_k: int = 5) -> list[dict[str, Any]]:
    ranked = sorted(predictions.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    return [{"descriptor": k, "score": float(v)} for k, v in ranked]


def predict_sample_smell(molecules: list[dict[str, Any]]) -> dict[str, Any]:
    """Weighted aggregation of per-ingredient predictions (weights normalised)."""
    if not molecules:
        raise ValueError("No molecules supplied")
    total = sum(float(m.get("weight", 1.0)) for m in molecules)
    if total <= 0:
        raise ValueError("Weights must sum to > 0")
    agg: dict[str, float] = {}
    per_molecule = []
    for m in molecules:
        w = float(m.get("weight", 1.0)) / total
        result = predict_molecule_smell(m["smiles"])
        per_molecule.append({"name": m.get("name", m["smiles"]), "weight": w, **result})
        for label, score in result["predictions"].items():
            agg[label] = agg.get(label, 0.0) + w * score
    return {
        "aggregated_predictions": agg,
        "top_descriptors": get_top_descriptors(agg, top_k=5),
        "per_molecule": per_molecule,
        "aggregation": "weight-weighted mean of per-ingredient scores (weights from samples.json)",
    }
