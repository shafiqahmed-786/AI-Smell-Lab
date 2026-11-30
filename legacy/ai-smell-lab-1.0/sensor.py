"""Simulated 8-channel electronic nose.

IMPORTANT LIMITATION: these are virtual, simulated channels — NOT eight
independently validated physical gas sensors. This is an educational model
demonstrating the ML pipeline, not a physically calibrated e-nose.
See docs/LIMITATIONS.md.
"""
from __future__ import annotations

import logging
from typing import Any

import numpy as np

from config import N_SENSORS, SIMULATOR_VERSION

logger = logging.getLogger(__name__)

# Each channel: weights over [MolWt/500, LogP/5 (shifted), TPSA/150, O count/5,
# N count/3, S count/2, aromatic rings/3, volatility proxy (1-MolWt/500)]
# plus a bias. Sensitivities differ per channel by design.
CHANNEL_WEIGHTS = np.array([
    [0.55, 0.70, -0.20, 0.30, 0.10, 0.15, 0.40, 0.60],
    [0.30, 0.90, -0.35, 0.10, 0.05, 0.10, 0.55, 0.75],
    [0.65, 0.20, 0.85, 0.90, 0.20, 0.10, 0.10, 0.30],
    [0.40, 0.45, 0.30, 0.25, 0.95, 0.20, 0.30, 0.40],
    [0.35, 0.35, 0.25, 0.15, 0.15, 0.98, 0.20, 0.35],
    [0.70, 0.60, -0.10, 0.45, 0.10, 0.30, 0.85, 0.50],
    [0.25, 0.80, 0.10, 0.20, 0.10, 0.10, 0.25, 0.95],
    [0.50, 0.30, 0.60, 0.70, 0.40, 0.40, 0.45, 0.20],
], dtype=float)
CHANNEL_BIASES = np.array([0.05, 0.0, 0.08, 0.02, 0.0, 0.06, 0.03, 0.04])
NOISE_STD = 0.05


def molecular_sensor_features(smiles: str) -> np.ndarray:
    """8-dim normalised chemical feature vector for one molecule."""
    from rdkit import Chem
    from rdkit.Chem import Descriptors, rdMolDescriptors

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES: {smiles!r}")
    mw = Descriptors.MolWt(mol)
    logp = Descriptors.MolLogP(mol)
    tpsa = rdMolDescriptors.CalcTPSA(mol)
    o = sum(1 for a in mol.GetAtoms() if a.GetAtomicNum() == 8)
    n = sum(1 for a in mol.GetAtoms() if a.GetAtomicNum() == 7)
    s = sum(1 for a in mol.GetAtoms() if a.GetAtomicNum() == 16)
    arom = rdMolDescriptors.CalcNumAromaticRings(mol)
    volatility = max(0.0, min(1.0, 1.0 - mw / 500.0))
    return np.array([
        min(mw / 500.0, 1.0),
        max(0.0, min(1.0, (logp + 2.0) / 7.0)),
        min(tpsa / 150.0, 1.0),
        min(o / 5.0, 1.0),
        min(n / 3.0, 1.0),
        min(s / 2.0, 1.0),
        min(arom / 3.0, 1.0),
        volatility,
    ], dtype=float)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -10, 10)))


def simulate_sniff(molecules: list[dict[str, Any]], seed: int | None = None) -> dict[str, float]:
    """Simulate one sniff of a mixture.

    molecules: list of {"smiles": str, "weight": float}. Weights are
    normalised internally. Returns sensor_1..sensor_8 (0..1) + humidity (%).
    A fixed seed gives reproducible output; None gives a fresh noisy reading.
    """
    rng = np.random.default_rng(seed)
    if not molecules:
        raise ValueError("No molecules supplied for sniff")
    total = sum(float(m.get("weight", 1.0)) for m in molecules)
    if total <= 0:
        raise ValueError("Molecule weights must sum to > 0")
    agg = np.zeros(8)
    for m in molecules:
        feat = molecular_sensor_features(m["smiles"])
        agg += (float(m.get("weight", 1.0)) / total) * feat
    humidity = float(rng.uniform(30.0, 70.0))
    # Humidity slightly raises polar-channel response (channels 3 and 8)
    humidity_factor = (humidity - 50.0) / 100.0
    raw = CHANNEL_WEIGHTS @ agg + CHANNEL_BIASES
    raw[2] += 0.15 * humidity_factor
    raw[7] += 0.10 * humidity_factor
    # Clipped linear response (not a saturating sigmoid): the weighted sums
    # span ~0.2–1.1, so clipping to [0,1] preserves between-mixture differences
    # instead of compressing every channel toward 1.0.
    response = np.clip(raw, 0.0, 1.0)
    noise = rng.normal(0.0, NOISE_STD, size=N_SENSORS)
    readings = np.clip(response + noise, 0.0, 1.0)
    out: dict[str, float] = {f"sensor_{i+1}": float(round(v, 4)) for i, v in enumerate(readings)}
    out["humidity"] = float(round(humidity, 1))
    return out


def average_readings(readings: list[dict[str, float]]) -> dict[str, float]:
    """Mean of several sniff readings (sensor channels + humidity).

    Averaging cancels part of the per-sniff Gaussian noise (sigma=0.05), so
    the averaged vector is a more reliable classifier input than one sniff.
    Measured on the trained nose (60 fresh trials per sample, 360 total):
    single sniff 304/360 correct, 5-sniff averaged vector 335/360.
    """
    if not readings:
        raise ValueError("No readings supplied to average")
    out: dict[str, float] = {}
    for i in range(N_SENSORS):
        key = f"sensor_{i+1}"
        vals = [float(r[key]) for r in readings]
        out[key] = float(round(sum(vals) / len(vals), 4))
        out[f"{key}_std"] = float(round(float(np.std(vals)), 4))
    out["humidity"] = float(round(sum(float(r["humidity"]) for r in readings) / len(readings), 1))
    out["n_sniffs"] = len(readings)
    return out


def simulate_sniff_repeated(molecules: list[dict[str, Any]], n: int = 5,
                            seed: int | None = None) -> dict[str, Any]:
    """Sniff the same mixture ``n`` times and average the readings.

    A fixed seed gives reproducible output; None gives fresh noisy sniffs.
    Returns the averaged reading (compatible with ``readings_to_vector``)
    plus per-channel std and the individual sniffs under ``"sniffs"``.
    """
    if n < 2:
        raise ValueError("Repeated sniffing needs n >= 2")
    rng = np.random.default_rng(seed)
    seeds = [int(rng.integers(0, 10**6)) for _ in range(n)]
    sniffs = [simulate_sniff(molecules, seed=s) for s in seeds]
    averaged = average_readings(sniffs)
    averaged["sniffs"] = sniffs
    return averaged


def readings_to_vector(readings: dict[str, float]) -> np.ndarray:
    return np.array([readings[f"sensor_{i+1}"] for i in range(N_SENSORS)], dtype=float)


def sensor_feature_names() -> list[str]:
    return [f"sensor_{i+1}" for i in range(N_SENSORS)]


def simulator_info() -> dict[str, Any]:
    return {
        "simulator_version": SIMULATOR_VERSION,
        "n_channels": N_SENSORS,
        "noise_std": NOISE_STD,
        "humidity_range_percent": [30.0, 70.0],
        "limitation": "Simulated virtual channels, not validated physical gas sensors.",
    }
