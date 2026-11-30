"""E-nose simulation experiments (all SIMULATED; nothing here is measured sensor data).

Two training regimes x six classifier families x ten test scenarios, plus abstention.
Seeds: training and validation streams are disjoint from every test-scenario stream.
"""
from __future__ import annotations

import itertools
import json
import logging
import time
from dataclasses import replace
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from smell_lab import config as C
from smell_lab.enose.compounds import OOD_COMPOUNDS, feature_matrix, load_recipes
from smell_lab.enose.simulator import NARROW, RANDOMIZED, SIMULATOR_VERSION, make_dataset, simulate_recipe, simulator_info
from smell_lab.enose.uncertainty import AbstentionRule, NoveltyDetector
from smell_lab.repro import build_manifest, sha256_file, write_manifest

log = logging.getLogger(__name__)

SEEDS = {"train_randomized": 1001, "train_narrow": 1002, "val": 2001, "scenario_base": 3000}
N_TRAIN, N_VAL, N_TEST = 600, 200, 150


def classifier_zoo(seed: int = 42) -> dict:
    return {
        "rf_v1_config": lambda: RandomForestClassifier(n_estimators=300, random_state=seed, n_jobs=1),
        "random_forest": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=seed, n_jobs=1),
        "extra_trees": lambda: ExtraTreesClassifier(n_estimators=300, min_samples_leaf=3, random_state=seed, n_jobs=1),
        "hist_gradient_boosting": lambda: HistGradientBoostingClassifier(max_iter=150, learning_rate=0.1, random_state=seed),
        "logistic_regression": lambda: make_pipeline(StandardScaler(), LogisticRegression(C=10.0, max_iter=3000)),
        "svm_rbf": lambda: make_pipeline(StandardScaler(), SVC(C=3.0, probability=True, random_state=seed)),
    }


def _inputs(X: np.ndarray, hum: np.ndarray, use_hum: bool) -> np.ndarray:
    return np.hstack([X, hum.reshape(-1, 1) / 100.0]) if use_hum else X


def build_scenarios(recipes: dict, seed_base: int = SEEDS["scenario_base"]) -> dict[str, dict]:
    """Every scenario is generated once with its own RNG stream; none is used for fitting."""
    sc: dict[str, dict] = {}

    def known(name, cfg, desc, drop=0, k=0):
        X, y, h = make_dataset(recipes, N_TEST, seed_base + k, cfg, drop)
        sc[name] = {"X": X, "y": y, "hum": h, "unknown": False, "description": desc, "config": cfg.to_dict(), "drop_minor": drop}

    known("v1_like_conditions", NARROW, "Narrow nominal conditions emulating the v1 protocol (30-70 %RH, sigma 0.05, no nuisance variation).", k=0)
    known("standard", RANDOMIZED, "Held-out samples from the training-time randomised distribution (new seeds).", k=1)
    known("increased_noise", replace(RANDOMIZED, noise_sigma_range=(0.12, 0.20)), "Measurement noise sigma 0.12-0.20 (training: 0.03-0.08).", k=2)
    known("humidity_shift", replace(RANDOMIZED, humidity_range=(82.0, 95.0)), "Humidity 82-95 %RH, outside the 20-80 %RH training range.", k=3)
    known("sensor_drift", replace(RANDOMIZED, drift_scale=0.08, drift_time_range=(0.7, 1.0)), "Drift magnitude 4x training, late in the drift timeline.", k=4)
    known("mixture_ratio_shift", replace(RANDOMIZED, ratio_sigma=0.8), "Component-ratio log-sd 0.8 (training: 0.3).", k=5)
    known("partial_component_removal", RANDOMIZED, "Two minor components removed from each mixture, remainder renormalised.", drop=2, k=6)
    # --- unknown-class scenarios (the correct behaviour is to abstain)
    names = list(recipes)
    Xs, meta_pairs = [], []
    rng_base = seed_base + 7
    for pi, (a, b) in enumerate(itertools.combinations(range(len(names)), 2)):
        ra, rb = recipes[names[a]], recipes[names[b]]
        feats = np.vstack([ra["features"], rb["features"]])
        w = np.concatenate([0.5 * ra["weights"], 0.5 * rb["weights"]])
        X, meta = simulate_recipe(feats, w, 40, np.random.default_rng([rng_base, pi]), RANDOMIZED)
        Xs.append((X, meta["humidity_measured"]))
        meta_pairs += [f"{names[a]}+{names[b]}"] * 40
    sc["novel_mixtures"] = {"X": np.vstack([x for x, _ in Xs]), "hum": np.concatenate([h for _, h in Xs]),
                            "y": np.array(meta_pairs), "unknown": True,
                            "description": "50/50 blends of two known smell recipes (a combination never seen in training)."}
    ood_names = list(OOD_COMPOUNDS)
    ood_feats = feature_matrix([OOD_COMPOUNDS[n] for n in ood_names])
    Xo, ho, yo = [], [], []
    for i, n in enumerate(ood_names):                       # single compounds
        X, meta = simulate_recipe(ood_feats[i:i + 1], np.array([1.0]), 25, np.random.default_rng([seed_base + 8, i]), RANDOMIZED)
        Xo.append(X); ho.append(meta["humidity_measured"]); yo += [n] * 25
    rng = np.random.default_rng([seed_base + 9, 0])
    for j in range(12):                                     # random 2-3 compound OOD mixtures
        idx = rng.choice(len(ood_names), size=int(rng.integers(2, 4)), replace=False)
        X, meta = simulate_recipe(ood_feats[idx], rng.dirichlet(np.ones(len(idx))), 25, np.random.default_rng([seed_base + 10, j]), RANDOMIZED)
        Xo.append(X); ho.append(meta["humidity_measured"]); yo += ["+".join(ood_names[i] for i in idx)] * 25
    sc["out_of_distribution"] = {"X": np.vstack(Xo), "hum": np.concatenate(ho), "y": np.array(yo), "unknown": True,
                                 "description": "Common VOCs belonging to none of the six classes (single compounds and 2-3 compound mixtures)."}
    return sc


def _boot_acc_ci(correct: np.ndarray, B: int = 1000, seed: int = 0) -> list[float]:
    rng = np.random.default_rng(seed)
    n = len(correct)
    accs = [correct[rng.integers(0, n, n)].mean() for _ in range(B)]
    return [float(np.percentile(accs, 2.5)), float(np.percentile(accs, 97.5))]


def evaluate_known(y, pred, rejected) -> dict:
    classes = sorted(set(y.tolist()))
    p, r, f, _ = precision_recall_fscore_support(y, pred, labels=classes, zero_division=0)
    acc_mask = ~rejected
    correct = (pred == y)
    return {"accuracy": float(accuracy_score(y, pred)), "accuracy_ci95": _boot_acc_ci(correct),
            "macro_f1": float(f1_score(y, pred, average="macro", labels=classes, zero_division=0)),
            "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
            "per_class": {c: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i])} for i, c in enumerate(classes)},
            "coverage_after_abstention": float(acc_mask.mean()),
            "false_rejection_rate": float(rejected.mean()),
            "selective_accuracy_accepted_only": float(correct[acc_mask].mean()) if acc_mask.any() else None}


def run_enose_experiments(out_dir: Path = C.NOSE_ARTIFACTS, seed: int = C.RANDOM_SEED, target_frr: float = 0.05) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    recipes = load_recipes(C.SAMPLES_JSON)
    classes = list(recipes)
    data = {
        "randomized": make_dataset(recipes, N_TRAIN, SEEDS["train_randomized"], RANDOMIZED),
        "narrow": make_dataset(recipes, N_TRAIN, SEEDS["train_narrow"], NARROW),
    }
    Xval, yval, hval = make_dataset(recipes, N_VAL, SEEDS["val"], RANDOMIZED)
    scenarios = build_scenarios(recipes)
    zoo = classifier_zoo(seed)
    variants = [(name, False) for name in zoo] + [("random_forest", True)]       # +humidity-reading input variant
    results: list[dict] = []
    fitted: dict[tuple[str, str, bool], dict] = {}
    for regime, (Xtr, ytr, htr) in data.items():
        novelty = NoveltyDetector().fit(Xtr, ytr)
        nov_val = novelty.score(Xval)
        for cname, use_hum in variants:
            t0 = time.time()
            model = zoo[cname]().fit(_inputs(Xtr, htr, use_hum), ytr)
            proba_val = model.predict_proba(_inputs(Xval, hval, use_hum))
            conf_val = proba_val.max(1)
            pred_val = np.array(model.classes_)[proba_val.argmax(1)]
            rules = {f: AbstentionRule(f).fit(conf_val, nov_val) for f in (0.01, 0.05, 0.10)}
            entry = {"regime": regime, "classifier": cname, "uses_humidity_reading": use_hum, "fit_seconds": round(time.time() - t0, 1),
                     "val_standard": {"accuracy": float(accuracy_score(yval, pred_val)), "macro_f1": float(f1_score(yval, pred_val, average="macro"))},
                     "abstention_rules": {str(f): r.to_dict() for f, r in rules.items()}, "scenarios": {}}
            for sname, sc in scenarios.items():
                Z = _inputs(sc["X"], sc["hum"], use_hum)
                proba = model.predict_proba(Z)
                pred = np.array(model.classes_)[proba.argmax(1)]
                conf, nov = proba.max(1), novelty.score(sc["X"])
                per_rule = {}
                for f, rule in rules.items():
                    rej = rule.reject(conf, nov)
                    if sc["unknown"]:
                        per_rule[str(f)] = {"correct_rejection_rate": float(rej.mean()), "false_acceptance_rate": float((~rej).mean())}
                    else:
                        per_rule[str(f)] = evaluate_known(sc["y"], pred, rej)
                if sc["unknown"]:
                    entry["scenarios"][sname] = {"abstention": per_rule, "n": int(len(sc["y"])),
                                                 "forced_choice_distribution": {c: int((pred == c).sum()) for c in classes}}
                else:
                    ev = evaluate_known(sc["y"], pred, np.zeros(len(pred), dtype=bool))
                    ev["abstention"] = {k: {kk: vv for kk, vv in v.items() if kk in ("coverage_after_abstention", "false_rejection_rate", "selective_accuracy_accepted_only")}
                                        for k, v in per_rule.items()}
                    entry["scenarios"][sname] = ev
            results.append(entry)
            fitted[(regime, cname, use_hum)] = {"model": model, "novelty": novelty, "rules": rules, "entry": entry}
            log.info("regime=%s clf=%s hum=%s val_acc=%.3f std_acc=%.3f", regime, cname, use_hum,
                     entry["val_standard"]["accuracy"], entry["scenarios"]["standard"]["accuracy"])
    (out_dir / "results.json").write_text(json.dumps(results, indent=2))

    # --- selection: highest VALIDATION macro-F1 among randomized-regime classifiers (never test)
    cand = [r for r in results if r["regime"] == "randomized"]
    best = max(cand, key=lambda r: r["val_standard"]["macro_f1"])
    fit = fitted[("randomized", best["classifier"], best["uses_humidity_reading"])]

    # --- multi-sniff averaging (does averaging repeated readings help? standard conditions)
    sniff = {}
    for S in (1, 3, 5, 10):
        X, y, h = make_dataset(recipes, N_TEST, SEEDS["scenario_base"] + 50, replace(RANDOMIZED, n_sniffs=S))
        pred = fit["model"].predict(_inputs(X, h, best["uses_humidity_reading"]))
        sniff[str(S)] = {"accuracy": float(accuracy_score(y, pred)), "macro_f1": float(f1_score(y, pred, average="macro"))}

    sc = scenarios["standard"]
    pred = fit["model"].predict(_inputs(sc["X"], sc["hum"], best["uses_humidity_reading"]))
    cm = confusion_matrix(sc["y"], pred, labels=classes)
    bundle = {"model": fit["model"], "novelty": fit["novelty"], "rule": fit["rules"][target_frr], "classes": classes,
              "use_humidity": best["uses_humidity_reading"],
              "meta": {"model_version": C.MODEL_VERSION, "simulator_version": SIMULATOR_VERSION, "classifier": best["classifier"],
                       "regime": "randomized", "target_frr": target_frr, "mode": "simulation",
                       "validation": best["val_standard"], "seed": seed,
                       "limitation": "Trained and evaluated on simulated data only; no physical sensor validation."}}
    C.NOSE_MODEL_DIR.mkdir(parents=True, exist_ok=True)
    path = C.NOSE_MODEL_DIR / "bundle.joblib"
    joblib.dump(bundle, path, compress=("zlib", 6))
    (C.NOSE_MODEL_DIR / "metadata.json").write_text(json.dumps(bundle["meta"] | {"classes": classes, "bundle_sha256": sha256_file(path)}, indent=2))
    summary = {"selected": {"classifier": best["classifier"], "uses_humidity_reading": best["uses_humidity_reading"], "regime": "randomized",
                            "selection_rule": "highest validation macro-F1 (randomized regime, standard conditions)"},
               "selected_confusion_matrix_standard": {"labels": classes, "matrix": cm.tolist()},
               "sniff_averaging_selected": sniff,
               "scenario_descriptions": {k: v["description"] for k, v in scenarios.items()},
               "bundle": {"path": str(path.relative_to(C.PROJECT_ROOT)), "sha256": sha256_file(path), "bytes": path.stat().st_size},
               "simulator": simulator_info(RANDOMIZED), "narrow_config": NARROW.to_dict(),
               "sample_counts": {"train_per_class": N_TRAIN, "val_per_class": N_VAL, "test_per_class": N_TEST}, "seconds": round(time.time() - t_start, 1)}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    write_manifest(out_dir / "manifest.json", build_manifest(
        task="electronic-nose simulation experiments (SIMULATED data only)", seeds=SEEDS | {"model": seed},
        simulator=simulator_info(RANDOMIZED), samples_json_sha256=sha256_file(C.SAMPLES_JSON),
        selected=summary["selected"], bundle=summary["bundle"],
        methodology="train/val/test streams are independent RNG streams; thresholds from validation in-distribution quantiles"))
    return summary
