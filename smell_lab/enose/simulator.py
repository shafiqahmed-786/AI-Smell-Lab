"""Domain-randomised simulator of an 8-channel electronic nose (v2).

THIS IS A SIMULATION.  It is not a physical model of a BME688 or of any validated
sensor.  Every numeric range below is an ASSUMED parameter chosen to create plausible
nuisance variation; none is measured.  See docs/EXPERIMENTS.md for the design.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

SIMULATOR_VERSION = "2.0.0"
N_CHANNELS = 8

# rows: channels; columns: smell_lab.enose.compounds.SENSOR_FEATURE_NAMES (assumed sensitivities)
CHANNEL_WEIGHTS = np.array([
    #  vol   carb  polar  O     N     S     arom  hbd
    [0.40, 0.80, -0.10, 0.10, 0.05, 0.10, 0.50, 0.05],   # ch1 non-polar / aromatic
    [0.70, 0.90, -0.20, 0.05, 0.05, 0.10, 0.30, 0.00],   # ch2 volatile hydrocarbons
    [0.30, 0.10, 0.80, 0.90, 0.15, 0.10, 0.10, 0.40],    # ch3 oxygenated / polar
    [0.30, 0.20, 0.30, 0.20, 0.95, 0.15, 0.15, 0.25],    # ch4 nitrogenous
    [0.30, 0.20, 0.10, 0.10, 0.15, 0.98, 0.10, 0.10],    # ch5 sulfur
    [0.20, 0.15, 0.25, 0.40, 0.10, 0.25, 0.85, 0.40],    # ch6 aromatic / phenolic
    [0.95, 0.25, 0.05, 0.10, 0.10, 0.10, 0.10, 0.05],    # ch7 volatility
    [0.15, 0.05, 0.60, 0.50, 0.30, 0.20, 0.30, 0.70],    # ch8 H-bond donors
])
# Row-normalise so that no channel saturates at nominal concentration (sum of positive weights = 1.5).
CHANNEL_WEIGHTS = CHANNEL_WEIGHTS / np.where(CHANNEL_WEIGHTS > 0, CHANNEL_WEIGHTS, 0).sum(1, keepdims=True) * 1.5
CHANNEL_BIAS = np.array([0.05, 0.0, 0.08, 0.02, 0.0, 0.06, 0.03, 0.04])
HUMIDITY_COEF = np.array([0.02, 0.0, 0.15, 0.02, 0.0, 0.02, 0.0, 0.10])   # per 100 %RH around 50 %RH
SATURATION = 0.35


@dataclass(frozen=True)
class SimConfig:
    humidity_range: tuple[float, float] = (20.0, 80.0)
    conc_range: tuple[float, float] = (0.6, 1.6)          # total concentration multiplier (log-uniform)
    ratio_sigma: float = 0.30                              # log-normal sigma on component weights
    noise_sigma_range: tuple[float, float] = (0.03, 0.08)
    gain_sigma: float = 0.05                               # device-to-device channel sensitivity
    baseline_sigma: float = 0.02                           # device baseline offset
    background_sigma: float = 0.03                         # additive background VOC level
    drift_scale: float = 0.02                              # per-channel drift magnitude at t=1
    drift_time_range: tuple[float, float] = (0.0, 0.5)     # position in the drift timeline
    n_sniffs: int = 1                                      # readings averaged per observation
    humidity_meas_sigma: float = 1.5                       # humidity-reading noise (%RH)

    def to_dict(self) -> dict:
        return asdict(self)


# v1-like narrow conditions: nominal mixture, fixed concentration, 30-70 %RH, sigma 0.05, no nuisance.
NARROW = SimConfig(humidity_range=(30.0, 70.0), conc_range=(1.0, 1.0), ratio_sigma=0.0,
                   noise_sigma_range=(0.05, 0.05), gain_sigma=0.0, baseline_sigma=0.0,
                   background_sigma=0.0, drift_scale=0.0, drift_time_range=(0.0, 0.0))
RANDOMIZED = SimConfig()


def _saturate(raw: np.ndarray) -> np.ndarray:
    return raw * (1.0 + SATURATION) / (1.0 + SATURATION * np.maximum(raw, 0.0))


def simulate_recipe(features: np.ndarray, weights: np.ndarray, n: int, rng: np.random.Generator,
                    cfg: SimConfig = RANDOMIZED, drop_minor: int = 0) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Simulate ``n`` observations of one recipe.  features: (K, 8); weights: (K,).

    Returns (X, meta) with X shaped (n, 8) in [0, 1] and meta holding the latent nuisance
    variables (humidity, concentration, ...) and the *measured* humidity reading.
    """
    K = len(weights)
    w = np.tile(weights, (n, 1)) * np.exp(rng.normal(0.0, cfg.ratio_sigma, (n, K)))
    if drop_minor > 0 and K > 1:
        major = int(np.argmax(weights))
        minors = [k for k in range(K) if k != major]
        for i in range(n):
            drop = rng.choice(minors, size=min(drop_minor, len(minors)), replace=False)
            w[i, drop] = 0.0
    w = w / w.sum(1, keepdims=True)
    f = w @ features                                           # (n, 8) mixture feature vector
    lo, hi = np.log(cfg.conc_range[0]), np.log(cfg.conc_range[1])
    conc = np.exp(rng.uniform(lo, hi, n)) if hi > lo else np.full(n, cfg.conc_range[0])
    hum = rng.uniform(*cfg.humidity_range, n)
    raw = conc[:, None] * (f @ CHANNEL_WEIGHTS.T) + CHANNEL_BIAS + HUMIDITY_COEF * ((hum - 50.0) / 100.0)[:, None]
    resp = _saturate(raw)
    gain = 1.0 + rng.normal(0.0, cfg.gain_sigma, (n, N_CHANNELS))
    offset = rng.normal(0.0, cfg.baseline_sigma, (n, N_CHANNELS))
    t = rng.uniform(*cfg.drift_time_range, n) if cfg.drift_time_range[1] > cfg.drift_time_range[0] else np.full(n, cfg.drift_time_range[0])
    drift_add = rng.normal(0.0, cfg.drift_scale, (n, N_CHANNELS)) * t[:, None]
    drift_mul = 1.0 + rng.normal(0.0, cfg.drift_scale, (n, N_CHANNELS)) * t[:, None]
    background = rng.normal(0.0, cfg.background_sigma, (n, N_CHANNELS))
    clean = resp * gain * drift_mul + offset + drift_add + background
    sigma = rng.uniform(*cfg.noise_sigma_range, n) if cfg.noise_sigma_range[1] > cfg.noise_sigma_range[0] else np.full(n, cfg.noise_sigma_range[0])
    noise = rng.normal(0.0, 1.0, (n, cfg.n_sniffs, N_CHANNELS)).mean(1) * sigma[:, None]
    X = np.clip(clean + noise, 0.0, 1.0)
    hum_meas = np.clip(hum + rng.normal(0.0, cfg.humidity_meas_sigma, n), 0.0, 100.0)
    return X, {"humidity": hum, "humidity_measured": hum_meas, "concentration": conc, "noise_sigma": sigma, "drift_t": t}


def make_dataset(recipes: dict[str, dict], n_per_class: int, seed: int, cfg: SimConfig,
                 drop_minor: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (X (N,8), y (N,) class names, humidity_measured (N,)) with a dedicated RNG stream."""
    Xs, ys, hs = [], [], []
    for ci, (name, r) in enumerate(recipes.items()):
        rng = np.random.default_rng([seed, ci])
        X, meta = simulate_recipe(r["features"], r["weights"], n_per_class, rng, cfg, drop_minor)
        Xs.append(X)
        ys += [name] * n_per_class
        hs.append(meta["humidity_measured"])
    return np.vstack(Xs), np.array(ys), np.concatenate(hs)


def simulator_info(cfg: SimConfig = RANDOMIZED) -> dict:
    return {"simulator_version": SIMULATOR_VERSION, "n_channels": N_CHANNELS, "config": cfg.to_dict(),
            "limitation": "Simulation with ASSUMED nuisance parameters; not a physical model of a BME688 or any validated sensor."}
