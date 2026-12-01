"""Framework-agnostic service layer: the ONLY place the HTTP API touches the existing ``smell_lab`` domain code.

No Streamlit imports.  Models/indexes are loaded lazily once (thread-safe) and reused.  Every function takes plain
dicts/bytes and returns JSON-safe dicts, so the same logic serves FastAPI (api.main) and the dependency-free
fallback server (api.stdlib_server).  Validation errors raise ``ApiError`` (structured, with an HTTP status).
"""
from __future__ import annotations

import base64
import importlib.util
import json
import tempfile
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from smell_lab import config as C
from smell_lab.chem.descriptors import functional_groups
from smell_lab.chem.minimol import SmilesError, parse_smiles
from smell_lab.enose.compounds import load_recipes
from smell_lab.enose.simulator import RANDOMIZED, simulate_recipe
from smell_lab.history import log_run, read_history
from smell_lab.molecular import batch as batch_mod
from smell_lab.molecular import mixture as mix_mod

API_VERSION = "2.1.0"
STARTED = time.time()
SIM_NOTICE = ("SIMULATION: synthetic sensor data with assumed parameters - not measured, not a validated BME688 or "
              "electronic-nose model.")
CHANNEL_ROLES = ["non-polar / aromatic", "volatile hydrocarbons", "oxygenated / polar", "nitrogenous", "sulfur",
                 "aromatic / phenolic", "volatility", "H-bond donors"]
CONDITIONS: dict[str, dict[str, Any]] = {
    "standard": {"label": "Standard", "overrides": {}},
    "increased_noise": {"label": "Increased noise", "overrides": {"noise_sigma_range": (0.12, 0.20)}},
    "humidity_shift": {"label": "Humidity shift (82-95 %RH)", "overrides": {"humidity_range": (82.0, 95.0)}},
    "sensor_drift": {"label": "Sensor drift", "overrides": {"drift_scale": 0.08, "drift_time_range": (0.7, 1.0)}},
    "mixture_ratio_shift": {"label": "Mixture-ratio shift", "overrides": {"ratio_sigma": 0.8}},
}
MAX_COMPONENTS, MAX_SMILES_LEN, MAX_OBS = 12, 400, 500


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details or {}

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": self.details}


# ------------------------------------------------------------------------------------------------ helpers
def py(o: Any) -> Any:
    """Recursively convert numpy / path objects to JSON-native types (NaN/inf -> None)."""
    if isinstance(o, dict):
        return {str(k): py(v) for k, v in o.items()}
    if isinstance(o, list | tuple):
        return [py(v) for v in o]
    if isinstance(o, np.ndarray):
        return py(o.tolist())
    if isinstance(o, np.generic):
        return py(o.item())
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, Path):
        return str(o)
    return o


def _int(p: dict, key: str, default: int, lo: int, hi: int) -> int:
    v = p.get(key, default)
    if isinstance(v, bool) or not isinstance(v, int | float) or int(v) != v:
        raise ApiError(422, "invalid_parameter", f"'{key}' must be an integer", {"field": key})
    if not lo <= int(v) <= hi:
        raise ApiError(422, "invalid_parameter", f"'{key}' must be between {lo} and {hi}", {"field": key, "min": lo, "max": hi})
    return int(v)


def _smiles(v: Any, field: str = "smiles") -> str:
    if not isinstance(v, str) or not v.strip():
        raise ApiError(422, "invalid_smiles", "SMILES is empty", {"field": field})
    s = v.strip()
    if len(s) > MAX_SMILES_LEN:
        raise ApiError(422, "invalid_smiles", f"SMILES longer than {MAX_SMILES_LEN} characters", {"field": field})
    return s


def _json_file(path: Path) -> Any | None:
    return json.loads(path.read_text()) if path.exists() else None


class _Registry:
    """Lazy singletons; one lock so concurrent first requests load each model exactly once."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._cache: dict[str, Any] = {}
        self._errors: dict[str, str] = {}

    def get(self, name: str, factory):
        with self._lock:
            if name not in self._cache:
                try:
                    self._cache[name] = factory()
                except FileNotFoundError as e:
                    self._errors[name] = str(e)
                    raise ApiError(503, "model_unavailable", str(e), {"component": name}) from e
                except Exception as e:  # incompatible bundle etc.
                    self._errors[name] = f"{type(e).__name__}: {e}"
                    raise ApiError(503, "model_unavailable", f"{name} failed to load: {e}", {"component": name}) from e
            return self._cache[name]

    def loaded(self, name: str) -> bool:
        return name in self._cache

    def error(self, name: str) -> str | None:
        return self._errors.get(name)

    def reset(self) -> None:
        with self._lock:
            self._cache.clear()
            self._errors.clear()


REG = _Registry()


def predictor():
    from smell_lab.molecular.predict import SmellPredictor
    return REG.get("molecular", SmellPredictor.load)


def nose():
    from smell_lab.enose.inference import NoseModel
    return REG.get("enose", NoseModel.load)


def index():
    from smell_lab.molecular.similarity import SimilarityIndex
    return REG.get("similarity", SimilarityIndex.from_dataset)


def explainer():
    from smell_lab.molecular.explain import Explainer
    return REG.get("explainer", lambda: Explainer(predictor()))


def recipes() -> dict:
    return REG.get("recipes", lambda: load_recipes(C.SAMPLES_JSON))


def warm_up() -> dict[str, str]:
    """Load everything once at start-up; returns a status per component (never raises)."""
    out = {}
    for name, fn in (("molecular", predictor), ("enose", nose), ("similarity", index), ("recipes", recipes)):
        try:
            fn()
            out[name] = "ok"
        except ApiError as e:
            out[name] = f"error: {e.message}"
    return out


def _pooled(p) -> list[bool]:
    return [m != "per_label" for m in p.b["calibrator"].mode]


def _rank(p, values: np.ndarray, k: int | None = None) -> list[dict]:
    pooled = _pooled(p)
    order = np.argsort(-values)
    if k:
        order = order[:k]
    return [{"rank": r + 1, "label": p.labels[i], "value": float(values[i]), "pooled_calibration": pooled[i]} for r, i in enumerate(order)]


def _value_note(p) -> dict:
    cal = p.meta["calibration"]
    return {"value_kind": p.value_kind,
            "calibration_note": ("Aggregate calibration passed a pre-set rule; descriptors marked † share a pooled "
                                 "calibrator and are individually unverified." if p.value_kind == "calibrated_probability"
                                 else "Values are model scores, not validated probabilities."),
            "n_pooled_labels": cal["n_pooled"]}


# ------------------------------------------------------------------------------------------------ health / overview
def health() -> dict:
    status = {}
    for name in ("molecular", "enose", "similarity"):
        status[name] = {"loaded": REG.loaded(name), "error": REG.error(name)}
    artifacts = {k: (C.PROJECT_ROOT / v).exists() for k, v in {
        "molecular_bundle": "models/smell_model_v2/bundle.joblib", "enose_bundle": "models/nose_v2/bundle.joblib",
        "dataset": "data/raw/curated_GS_LF_merged_4983.csv", "odor_map": "artifacts/odormap/odor_map.csv",
        "research_results": "artifacts/molecular/results.json"}.items()}
    ok = all(artifacts.values())
    return {"status": "ok" if ok else "degraded", "api_version": API_VERSION, "uptime_s": round(time.time() - STARTED, 1),
            "components": status, "artifacts": artifacts, "model_version": C.MODEL_VERSION,
            "project_root_independent_of_cwd": True}


def overview() -> dict:
    p = predictor()
    meta = p.meta
    res = _json_file(C.MOL_ARTIFACTS / "results.json") or []
    sel = {"split": "scaffold", "feature_set": meta["feature_set"], "model": meta["model"]}
    rand = next((r for r in res if (r["split"], r["feature_set"], r["model"]) == ("random", sel["feature_set"], sel["model"])), None)
    audit = _json_file(C.MOL_ARTIFACTS / "dataset_audit.json") or {}
    nsum = _json_file(C.NOSE_ARTIFACTS / "summary.json") or {}
    nres = _json_file(C.NOSE_ARTIFACTS / "results.json") or []
    n = nose()
    sel_n = nsum.get("selected", {})
    ne = next((r for r in nres if r["regime"] == "randomized" and r["classifier"] == sel_n.get("classifier")
               and r["uses_humidity_reading"] == sel_n.get("uses_humidity_reading")), None)
    scen = {k: v["accuracy"] for k, v in (ne or {}).get("scenarios", {}).items() if "accuracy" in v}
    t, ci = meta["test_metrics_scaffold"], meta["test_ci95"]
    v1 = _json_file(C.PROJECT_ROOT / "legacy/ai-smell-lab-1.0/models/smell_model/metadata.json") or {}
    return py({
        "dataset": {"molecules": audit.get("n_rows", C.EXPECTED_ROWS), "descriptors": meta["n_labels"], "sha256": audit.get("dataset_sha256"),
                    "multi_component": audit.get("multi_component_structures"), "inorganic": audit.get("structures_with_metal_or_inorganic_atoms"),
                    "labels_under_50_positives": (audit.get("label_prevalence") or {}).get("labels_with_<50_positives")},
        "molecular_model": {"name": meta["model"], "version": meta["model_version"], "featurizer": meta["featurizer"],
                            "feature_set": meta["feature_set"], "trained_on": meta["trained_on"], "value_kind": p.value_kind,
                            "scaffold_test": {"roc_auc_macro": t["roc_auc_macro"], "roc_auc_micro": t["roc_auc_micro"], "ap_macro": t["ap_macro"],
                                              "ap_micro": t["ap_micro"], "ci95": {k: [ci[k]["low"], ci[k]["high"]] for k in ci}},
                            "random_test": ({"roc_auc_macro": rand["test"]["roc_auc_macro"], "ap_macro": rand["test"]["ap_macro"]} if rand else None),
                            "v1_published": ({"roc_auc_macro": v1.get("roc_auc_macro"), "roc_auc_micro": v1.get("roc_auc_micro"),
                                              "ap_macro_subsampled": v1.get("pr_auc_macro_subsampled")} if v1 else None),
                            "calibration": {"aggregate_pass": meta["calibration"]["outputs_are_calibrated_probabilities"],
                                            "ece": meta["calibration"]["test_report"]["ece_uniform_10bins"],
                                            "brier": meta["calibration"]["test_report"]["brier_micro"],
                                            "n_pooled_labels": meta["calibration"]["n_pooled"]}},
        "enose": {"classifier": n.meta["classifier"], "mode": n.meta["mode"], "validation_macro_f1": n.meta["validation"]["macro_f1"],
                  "standard_accuracy": scen.get("standard"), "worst_scenario": (min(scen, key=lambda key: scen[key]) if scen else None),
                  "worst_accuracy": (min(scen.values()) if scen else None), "classes": n.classes, "simulation_notice": SIM_NOTICE},
        "engines": {"molecular": "Predicts 138 odor descriptors for a single molecule from a built-in ECFP-style fingerprint.",
                    "enose": "Simulates an 8-channel electronic nose under nuisance variation and classifies the smell, or abstains."},
        "honesty": ["The molecular model is a lightweight built-in fingerprint baseline, not the original OpenPOM MPNN.",
                    "Scaffold evaluation is reported separately from random-split evaluation.",
                    "The electronic nose is simulated. The BME688/ESP32 path has not been validated on hardware."],
        "model_status": {"molecular": "loaded", "enose": "loaded", "similarity_index": "loaded" if REG.loaded("similarity") else "on demand"},
        "api_version": API_VERSION,
    })


def samples() -> dict:
    R = recipes()
    return py({"samples": [{"name": name, "n_components": len(r["smiles"]),
                            "components": [{"name": nm, "smiles": s, "weight": float(w)} for nm, s, w in zip(r["names"], r["smiles"], r["weights"])]}
                           for name, r in R.items()], "simulation_notice": SIM_NOTICE})


# ------------------------------------------------------------------------------------------------ sniff
def sniff(payload: dict) -> dict:
    R = recipes()
    name = payload.get("sample")
    if name not in R:
        raise ApiError(422, "unknown_sample", f"unknown sample {name!r}", {"valid": list(R)})
    sniffs = _int(payload, "sniffs", 5, 1, 10)
    seed = _int(payload, "seed", 7, 0, 1_000_000)
    r, p, n = R[name], predictor(), nose()
    X, meta = simulate_recipe(r["features"], r["weights"], 1, np.random.default_rng(seed), replace(RANDOMIZED, n_sniffs=sniffs))
    pred = n.predict(X, meta["humidity_measured"])[0]
    mix = p.predict_mixture(list(zip(r["smiles"], r["weights"])))
    pooled = dict(zip(p.labels, _pooled(p)))
    comps = []
    for nm, smi, w in zip(r["names"], r["smiles"], r["weights"]):
        res = p.predict(smi)
        comps.append({"name": nm, "smiles": smi, "weight": float(w), "top": _rank(p, res.values, 5)})
    out = {
        "sample": name, "seed": seed, "sniffs": sniffs, "status": "simulation", "simulation_notice": SIM_NOTICE,
        "sensor": {"channels": [{"id": f"ch{i + 1}", "role": CHANNEL_ROLES[i], "value": float(X[0][i]), "saturated": bool(X[0][i] >= 0.999)} for i in range(8)],
                   "humidity_measured": float(meta["humidity_measured"][0])},
        "enose": {"prediction": pred["prediction"], "forced_choice": pred["forced_choice"], "confidence_score": pred["confidence_score"],
                  "novelty_score": pred["novelty_score"], "rejected": pred["rejected"],
                  "class_scores": sorted(({"label": k, "score": v} for k, v in pred["class_scores"].items()), key=lambda d: -d["score"]),
                  "thresholds": n.b["rule"].to_dict(), "note": pred["note"]},
        "molecular": {"top": [{"rank": i + 1, "label": lab, "value": v, "pooled_calibration": pooled[lab]} for i, (lab, v) in enumerate(mix["top"])],
                      "components": comps, "caveat": mix["caveat"], **_value_note(p),
                      "separation_note": "The e-nose verdict classifies simulated sensor readings; the descriptor list is a separate molecular-model prediction."},
    }
    log_run("sniff", {"sample": name, "sniffs": sniffs, "seed": seed, "api": "v1"}, {"prediction": pred["prediction"], "confidence_score": pred["confidence_score"]})
    return py(out)


# ------------------------------------------------------------------------------------------------ molecules
def _rdkit_svg(smiles: str) -> str | None:
    """Optional: only when RDKit is installed.  Unverified in the authoring sandbox (RDKit absent)."""
    if importlib.util.find_spec("rdkit") is None:
        return None
    try:
        from rdkit import Chem
        from rdkit.Chem.Draw import rdMolDraw2D
        m = Chem.MolFromSmiles(smiles)
        if m is None:
            return None
        d = rdMolDraw2D.MolDraw2DSVG(360, 260)
        d.DrawMolecule(m)
        d.FinishDrawing()
        return d.GetDrawingText()
    except Exception:
        return None


def molecule_predict(payload: dict) -> dict:
    smi = _smiles(payload.get("smiles"))
    top_k = _int(payload, "top_k", 15, 1, 138)
    similar_k = _int(payload, "similar_k", 5, 0, 20)
    p = predictor()
    res = p.predict(smi)
    if not res.valid:
        raise ApiError(422, "invalid_smiles", f"Invalid SMILES: {res.error}", {"field": "smiles"})
    mol = parse_smiles(smi)
    ranked = _rank(p, res.values)
    label = payload.get("explain_label") or ranked[0]["label"]
    if label not in p.labels:
        raise ApiError(422, "unknown_descriptor", f"unknown descriptor {label!r}", {"field": "explain_label"})
    explanation, expl_note = None, None
    try:
        e = explainer().explain(smi, label, 8)
        explanation = {"label": e["label"], "source": e["explanation_source"], "fidelity_mean_spearman": e["surrogate_fidelity_mean_spearman"],
                       "bits": e["bit_contributions"], "atoms": e["atom_attribution"], "disclaimer": e["disclaimer"]}
    except ApiError as err:
        expl_note = err.message
    except FileNotFoundError:
        expl_note = "Linear surrogate not built: run python -m smell_lab.cli build-explainer"
    similar = index().search(smi, k=similar_k) if similar_k else []
    in_ref = bool(similar and similar[0]["tanimoto"] >= 0.9999)
    return py({
        "smiles": smi, "valid": True,
        "properties": {"formula": res.formula, "mol_weight": res.mol_weight, "heavy_atoms": mol.n_heavy, "rings": mol.n_rings(),
                       "aromatic_rings": mol.n_aromatic_rings(), "functional_groups": {k.replace("fg_", ""): v for k, v in functional_groups(mol).items() if v}},
        "predictions": ranked[:top_k], "n_descriptors": len(ranked), **_value_note(p),
        "graph": {"atoms": [{"i": i, "symbol": a.symbol, "aromatic": a.aromatic, "charge": a.charge, "h": mol.hcount[i]} for i, a in enumerate(mol.atoms)],
                  "bonds": [[i, j, o] for (i, j), o in mol.bonds.items()]},
        "structure_svg": _rdkit_svg(smi), "structure_note": ("Skeletal depiction from RDKit." if _rdkit_svg(smi) else
                                                           "RDKit is not installed: showing the atom-bond graph (force layout), not a skeletal structure."),
        "explanation": explanation, "explanation_note": expl_note, "similar": similar, "in_reference_set": in_ref,
        "reference_annotations": similar[0]["odor_annotations"] if in_ref else [],
        "caveats": ["Predictions are model outputs for exploration, not sensory-panel results.",
                    "Attribution describes the model (or a linear surrogate), not causal chemistry."],
    })


def similarity(payload: dict) -> dict:
    from smell_lab.molecular.similarity import CAVEAT
    smi = _smiles(payload.get("smiles"))
    k = _int(payload, "k", 8, 1, 50)
    try:
        rows = index().search(smi, k=k, exclude_exact=bool(payload.get("exclude_exact", False)))
    except SmilesError as e:
        raise ApiError(422, "invalid_smiles", f"Invalid SMILES: {e}", {"field": "smiles"}) from e
    return py({"query": smi, "k": k, "results": rows, "caveat": CAVEAT})


def molecule_batch(data: bytes, top_k: int = 5, include_all: bool = False, column: str | None = None) -> dict:
    if not isinstance(top_k, int) or not 1 <= top_k <= 10:
        raise ApiError(422, "invalid_parameter", "'top_k' must be between 1 and 10", {"field": "top_k"})
    try:
        df, col = batch_mod.read_smiles_csv(data, column)
    except batch_mod.BatchInputError as e:
        status = 413 if "larger than" in str(e) else 422
        raise ApiError(status, "invalid_upload", str(e)) from e
    out, summary = batch_mod.analyze(df, col, predictor(), top_k, include_all)
    preview = json.loads(out.head(500).to_json(orient="records"))
    dist = out.loc[out["valid"], "top1_descriptor"].value_counts().head(12).to_dict() if out["valid"].any() else {}
    log_run("batch", {"top_k": top_k, "include_all": include_all}, {k: summary[k] for k in ("n_rows", "n_valid", "n_invalid")})
    return py({"summary": summary, "columns_in_preview": [c for c in out.columns if c in preview[0]] if preview else [], "rows": preview,
               "rows_total": len(out), "preview_limit": 500, "csv": out.to_csv(index=False),
               "top1_distribution": [{"label": k, "count": int(v)} for k, v in dist.items()],
               "limits": {"max_bytes": C.MAX_UPLOAD_BYTES, "max_rows": C.MAX_BATCH_ROWS}, "stored": False})


# ------------------------------------------------------------------------------------------------ mixtures
def _components(payload: dict, p) -> list[dict]:
    comps = payload.get("components")
    if not isinstance(comps, list) or not 1 <= len(comps) <= MAX_COMPONENTS:
        raise ApiError(422, "invalid_parameter", f"'components' must be a list of 1-{MAX_COMPONENTS} items", {"field": "components"})
    out: list[dict[str, str | float]] = []
    bad: list[dict[str, str | int]] = []
    for i, c in enumerate(comps):
        if not isinstance(c, dict):
            raise ApiError(422, "invalid_parameter", "each component must be an object", {"index": i})
        w = c.get("weight", 1.0)
        if isinstance(w, bool) or not isinstance(w, int | float) or not bool(np.isfinite(w)) or w < 0:
            raise ApiError(422, "invalid_weight", "weights must be finite numbers >= 0", {"index": i})
        name = str(c.get("name") or f"Component {i + 1}")[:40]
        smi = _smiles(c.get("smiles"), f"components[{i}].smiles")
        if not p.predict(smi).valid:
            bad.append({"index": i, "name": name, "smiles": smi})
        out.append({"name": name, "smiles": smi, "weight": float(w)})
    if bad:
        raise ApiError(422, "invalid_smiles", "invalid SMILES in mixture", {"components": bad})
    if sum(float(c["weight"]) for c in out) <= 0:
        raise ApiError(422, "invalid_weight", "at least one weight must be positive")
    return out


def mixture_predict(payload: dict) -> dict:
    p, n = predictor(), nose()
    comps = _components(payload, p)
    sniffs = _int(payload, "sniffs", 1, 1, 10)
    seed = _int(payload, "seed", 0, 0, 1_000_000)
    n_obs = _int(payload, "n_readings", 30, 5, 200)
    res = p.predict_mixture([(c["smiles"], c["weight"]) for c in comps])
    w = mix_mod.normalise([c["weight"] for c in comps])
    pooled = dict(zip(p.labels, _pooled(p)))
    X, h = mix_mod.simulate_mixture_readings([c["smiles"] for c in comps], [c["weight"] for c in comps], n_obs, seed, replace(RANDOMIZED, n_sniffs=sniffs))
    verdicts: dict[str, int] = {}
    for o in n.predict(X, h):
        verdicts[o["prediction"]] = verdicts.get(o["prediction"], 0) + 1
    sweep = None
    if payload.get("sweep", True) and len(comps) >= 2:
        sweep = [{"weight_b": s["weight_b"], "top": [{"label": l, "value": v} for l, v in s["top"]]}
                 for s in mix_mod.ratio_sweep(p, comps[0]["smiles"], comps[1]["smiles"], 7, 5)]
    top_labels = [lab for lab, _ in res["top"]]
    comp_vals = [p.predict(c["smiles"]).values for c in comps]
    comp_out = [{**c, "normalized_weight": float(w[i]), "top": _rank(p, comp_vals[i], 4),
                 "profile": {lab: float(comp_vals[i][p.labels.index(lab)]) for lab in top_labels}} for i, c in enumerate(comps)]
    sweep_matrix = None
    if sweep:   # full value vectors at each ratio step, from the same predict_mixture used everywhere else
        steps = [s_["weight_b"] for s_ in sweep]
        vecs = [p.predict_mixture([(comps[0]["smiles"], 1.0 - t), (comps[1]["smiles"], t)])["values"] for t in steps]
        peak = np.max(np.vstack(vecs), axis=0)
        pick = [int(i) for i in np.argsort(-peak)[:8]]
        sweep_matrix = {"weights_b": steps, "labels": [p.labels[i] for i in pick], "values": [[float(v[i]) for v in vecs] for i in pick]}
    log_run("mixture", {"n_components": len(comps), "seed": seed, "api": "v1"}, {"top1": res["top"][0][0]})
    return py({"components": comp_out, "weights": w, "top": [{"rank": i + 1, "label": l, "value": v, "pooled_calibration": pooled[l]} for i, (l, v) in enumerate(res["top"])],
               "caveat": res["caveat"], "weight_note": mix_mod.WEIGHT_NOTE, **_value_note(p),
               "sensor": {"status": "simulation", "simulation_notice": SIM_NOTICE, "n_readings": n_obs, "sniffs": sniffs, "mean": X.mean(0), "std": X.std(0),
                          "verdicts": [{"label": k, "count": v} for k, v in sorted(verdicts.items(), key=lambda kv: -kv[1])], "roles": CHANNEL_ROLES},
               "sweep": sweep, "sweep_matrix": sweep_matrix, "sweep_between": [comps[0]["name"], comps[1]["name"]] if sweep else None})


# ------------------------------------------------------------------------------------------------ odor map
def odor_map() -> dict:
    import pandas as pd

    def build():
        d = C.ARTIFACTS_DIR / "odormap"
        if not (d / "odor_map.csv").exists():
            raise FileNotFoundError("odor map artifacts missing: run python -m smell_lab.cli odor-map")
        df = pd.read_csv(d / "odor_map.csv")
        summ = json.loads((d / "odor_map_summary.json").read_text())
        return {"n": len(df), "x": df.pc1.round(4).tolist(), "y": df.pc2.round(4).tolist(), "cluster": df.cluster.astype(int).tolist(),
                "smiles": df.smiles.tolist(), "top_labels": df.top_labels.fillna("").tolist(), "n_labels": df.n_labels.astype(int).tolist(), "summary": summ}
    data = REG.get("odor_map", build)
    return py({**data, "warning": "2-D proximity is not odor similarity; see the correlations in summary."})


# ------------------------------------------------------------------------------------------------ e-nose
def enose_simulate(payload: dict) -> dict:
    R, n = recipes(), nose()
    name = payload.get("sample")
    if name not in R:
        raise ApiError(422, "unknown_sample", f"unknown sample {name!r}", {"valid": list(R)})
    cond = payload.get("condition", "standard")
    if cond not in CONDITIONS:
        raise ApiError(422, "unknown_condition", f"unknown condition {cond!r}", {"valid": list(CONDITIONS)})
    sniffs = _int(payload, "sniffs", 1, 1, 10)
    n_obs = _int(payload, "n_obs", 100, 10, MAX_OBS)
    seed = _int(payload, "seed", 11, 0, 1_000_000)
    r = R[name]
    cfg = replace(RANDOMIZED, n_sniffs=sniffs, **CONDITIONS[cond]["overrides"])
    X, meta = simulate_recipe(r["features"], r["weights"], n_obs, np.random.default_rng(seed), cfg)
    out = n.predict(X, meta["humidity_measured"])
    dist: dict[str, int] = {}
    for o in out:
        dist[o["prediction"]] = dist.get(o["prediction"], 0) + 1
    forced = float(np.mean([o["forced_choice"] == name for o in out]))
    log_run("enose", {"sample": name, "condition": cond, "sniffs": sniffs, "n_obs": n_obs, "seed": seed, "api": "v1"}, {"forced_choice_accuracy": forced})
    return py({"sample": name, "condition": cond, "condition_label": CONDITIONS[cond]["label"], "sniffs": sniffs, "n_obs": n_obs, "seed": seed,
               "status": "simulation", "simulation_notice": SIM_NOTICE,
               "forced_choice_accuracy": forced, "abstention_rate": float(np.mean([o["rejected"] for o in out])),
               "distribution": [{"label": k, "count": v} for k, v in sorted(dist.items(), key=lambda kv: -kv[1])],
               "sensor": {"mean": X.mean(0), "std": X.std(0), "roles": CHANNEL_ROLES, "humidity_mean": float(np.mean(meta["humidity_measured"]))},
               "conditions": [{"id": k, "label": v["label"]} for k, v in CONDITIONS.items()]})


def enose_results() -> dict:
    res, summ = _json_file(C.NOSE_ARTIFACTS / "results.json"), _json_file(C.NOSE_ARTIFACTS / "summary.json")
    if not res or not summ:
        raise ApiError(503, "artifact_missing", "e-nose experiment artifacts missing: run python -m smell_lab.cli train-enose")
    rows = []
    for e in res:
        row = {"regime": e["regime"], "classifier": e["classifier"] + ("+hum" if e["uses_humidity_reading"] else ""), "val_macro_f1": e["val_standard"]["macro_f1"], "scenarios": {}}
        for k, v in e["scenarios"].items():
            if "accuracy" in v:
                row["scenarios"][k] = {"accuracy": v["accuracy"], "macro_f1": v["macro_f1"], "balanced_accuracy": v["balanced_accuracy"], "ci95": v["accuracy_ci95"]}
            else:
                a = v["abstention"].get("0.05", {})
                row["scenarios"][k] = {"correct_rejection_rate": a.get("correct_rejection_rate"), "false_acceptance_rate": a.get("false_acceptance_rate"), "unknown_scenario": True}
        rows.append(row)
    return py({"selected": summ["selected"], "confusion_matrix": summ["selected_confusion_matrix_standard"], "sniff_averaging": summ["sniff_averaging_selected"],
               "scenario_descriptions": summ["scenario_descriptions"], "rows": rows, "simulation_notice": SIM_NOTICE})


# ------------------------------------------------------------------------------------------------ research
def research() -> dict:
    res = _json_file(C.MOL_ARTIFACTS / "results.json")
    summ = _json_file(C.MOL_ARTIFACTS / "summary.json")
    if not res or not summ:
        raise ApiError(503, "artifact_missing", "molecular experiment artifacts missing: run python -m smell_lab.cli train-molecular")
    meta = _json_file(C.SMELL_MODEL_DIR / "metadata.json") or {}
    configs = [{"split": r["split"], "feature_set": r["feature_set"], "model": r["model"], "val_ap_macro": r["val"]["ap_macro"],
                "roc_auc_macro": r["test"]["roc_auc_macro"], "roc_auc_micro": r["test"]["roc_auc_micro"], "ap_macro": r["test"]["ap_macro"], "ap_micro": r["test"]["ap_micro"],
                "ci95": {k: [v["low"], v["high"]] for k, v in r["test_ci95"].items()}, "f1_micro": r["test_threshold"]["f1_micro"],
                "hit_at_1": r["test_topk"]["hit@1"], "hit_at_5": r["test_topk"]["hit@5"], "fit_seconds": r["fit_seconds"]} for r in res]
    splits = _json_file(C.MOL_ARTIFACTS / "splits.json") or {}
    split_out = {k: {kk: vv for kk, vv in v.items() if kk != "per_label_support"} for k, v in splits.items()}
    rel = _json_file(C.MOL_ARTIFACTS / "reliability_selected.json")
    v1 = _json_file(C.PROJECT_ROOT / "legacy/ai-smell-lab-1.0/models/smell_model/metadata.json") or {}
    v1n = _json_file(C.PROJECT_ROOT / "legacy/ai-smell-lab-1.0/models/nose_metadata.json") or {}
    return py({
        "selected": summ["selected"], "selection_rule": summ["selection_rule"], "configs": configs, "stability": summ["stability"],
        "v1_protocol_reference": {"roc_auc_macro": summ["v1_protocol_reference"]["test"]["roc_auc_macro"], "roc_auc_micro": summ["v1_protocol_reference"]["test"]["roc_auc_micro"],
                                  "ap_macro": summ["v1_protocol_reference"]["test"]["ap_macro"], "note": summ["v1_protocol_reference"]["note"]},
        "v1_published": {"roc_auc_macro": v1.get("roc_auc_macro"), "roc_auc_micro": v1.get("roc_auc_micro"), "ap_macro_subsampled": v1.get("pr_auc_macro_subsampled"),
                         "n_test": v1.get("n_test"), "nose_accuracy": v1n.get("accuracy"), "nose_macro_f1": v1n.get("macro_f1")},
        "splits": split_out,
        "calibration": {"report": (meta.get("calibration") or {}).get("test_report"), "raw_report": (meta.get("calibration") or {}).get("raw_output_test_report"),
                        "raw_output_kind": (meta.get("calibration") or {}).get("raw_output_kind"), "reliability": rel, "caveat": (meta.get("calibration") or {}).get("caveat"),
                        "n_pooled": (meta.get("calibration") or {}).get("n_pooled"), "aggregate_pass": (meta.get("calibration") or {}).get("outputs_are_calibrated_probabilities")},
        "per_label": _json_file(C.MOL_ARTIFACTS / "per_label_selected_scaffold_test.json") or [],
        "dataset_audit": {k: v for k, v in (_json_file(C.MOL_ARTIFACTS / "dataset_audit.json") or {}).items() if k != "notes"},
        "odor_map": (_json_file(C.ARTIFACTS_DIR / "odormap" / "odor_map_summary.json") or {}),
        "enose": enose_results(),
        "manifests": {"molecular": _json_file(C.MOL_ARTIFACTS / "manifest.json"), "enose": _json_file(C.NOSE_ARTIFACTS / "manifest.json")},
        "bundle": summ["bundle"],
    })


# ------------------------------------------------------------------------------------------------ hardware
def hardware_status() -> dict:
    from smell_lab.hardware.protocol import GAS_RANGE_OHM, HEATER_PROFILES_C
    from smell_lab.hardware.readiness import (
        MIN_CLASSES,
        MIN_DISTINCT_DAYS,
        MIN_SESSIONS_PER_CLASS,
        MIN_VALID_CYCLES_PER_CLASS,
        MIN_VALID_FRACTION,
        dataset_report,
        real_classification_enabled,
    )
    have_serial: bool | str = importlib.util.find_spec("serial") is not None
    ports: list[dict] = []
    if have_serial:
        try:
            import serial.tools.list_ports
            ports = [{"device": x.device, "description": x.description} for x in serial.tools.list_ports.comports()]
        except Exception as e:
            ports = []
            have_serial = f"installed but port listing failed: {e}"
    rec = C.PROJECT_ROOT / "recordings"
    enabled, reasons = real_classification_enabled(rec)
    return py({
        "pyserial": {"installed": bool(have_serial) and not isinstance(have_serial, str), "detail": have_serial if isinstance(have_serial, str) else None},
        "ports": ports, "device_connected": False,
        "connection_note": "This endpoint lists serial ports only; it never opens or probes them, so no device is reported as connected.",
        "hardware_validated": False, "heater_profile_c": list(HEATER_PROFILES_C), "gas_range_ohm": list(GAS_RANGE_OHM),
        "acquisition": {"baud": 115200, "heater_ms_firmware_default": 150, "protocol": "v2: D2,seq,t_ms,temp,hum,press,g200,g250,g300,g350,status*CRC8", "firmware": "hardware/bme688_esp32/firmware_v2 (not compiled/tested on hardware)"},
        "readiness": {"real_classification_enabled": enabled, "blocking_reasons": reasons, "dataset": dataset_report(rec),
                      "thresholds": {"min_classes": MIN_CLASSES, "min_valid_cycles_per_class": MIN_VALID_CYCLES_PER_CLASS, "min_sessions_per_class": MIN_SESSIONS_PER_CLASS,
                                     "min_distinct_days": MIN_DISTINCT_DAYS, "min_valid_fraction": MIN_VALID_FRACTION}},
        "representation_note": "The software simulator has 8 channels. A BME688 heater sweep gives 4 time-multiplexed resistance readings from one sensing element; they are not 8 independent channels.",
    })


def hardware_dry_run(payload: dict) -> dict:
    import csv

    from smell_lab.hardware.recorder import SessionMeta, SimulatedDevice, record_session
    cycles = _int(payload, "cycles", 20, 5, 200)
    corrupt = _int(payload, "corrupt_every", 9, 0, 100)
    fail = _int(payload, "fail_gas_every", 13, 0, 100)
    seed = _int(payload, "seed", 1, 0, 1_000_000)
    with tempfile.TemporaryDirectory() as td:
        extra = (cycles // corrupt if corrupt else 0) + 3          # corrupted lines are consumed, so give the device spare lines
        s = record_session(SimulatedDevice(cycles + extra, seed=seed, corrupt_every=corrupt, fail_gas_every=fail),
                           SessionMeta("dryrun", "Test", mode="simulated_device"), Path(td), cycles, sleep=lambda _: None)
        with open(s["csv"], newline="") as f:
            rows = list(csv.DictReader(f))
    log_run("hardware_dry_run", {"cycles": cycles, "seed": seed, "api": "v1"}, {"counters": s["counters"]})
    return py({"mode": "simulated_device", "counts_as_real_data": False, "complete": s["complete"], "counters": s["counters"], "firmware": s["firmware"], "device": s["device"],
              "rows": [{k: r[k] for k in ("cycle", "device_ms", "seq", "temperature_c", "humidity_pct", "pressure_hpa", "gas_200c_ohm", "gas_250c_ohm", "gas_300c_ohm", "gas_350c_ohm", "valid", "issues")} for r in rows[:30]],
              "note": "Dry run with the simulated device; synthetic placeholder values; stored nowhere."})


def history(limit: int = 50) -> dict:
    limit = max(1, min(int(limit), 500))
    return py({"entries": list(reversed(read_history(limit=limit))), "limit": limit, "store": "local runs/history.jsonl; no accounts, uploads or raw inputs stored"})


def decode_b64(s: str) -> bytes:
    try:
        return base64.b64decode(s, validate=True)
    except Exception as e:
        raise ApiError(422, "invalid_upload", "file content is not valid base64") from e
