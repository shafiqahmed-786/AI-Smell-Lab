"""Reproducible molecular-odor experiment pipeline.

Protocol (fixed BEFORE looking at any test metric):
  * split: random 70/15/15 and scaffold 70/15/15 (seeded), plus the exact v1 protocol
    (random 85/15, seed 42) for a like-for-like reference;
  * grid: feature_set in {fp, fp+core, fp+ext} x model in {lr_balanced, lr_unweighted,
    extra_trees, random_forest, tanimoto_knn};
  * descriptor scaling is fitted on TRAIN only; thresholds and Platt calibrators are
    fitted on VALIDATION only; the test split is touched once per configuration;
  * the deployed configuration is selected by VALIDATION macro average precision on
    the scaffold split.
"""
from __future__ import annotations

import json
import logging
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.model_selection import train_test_split

from smell_lab import config as C
from smell_lab.chem.minimol import parse_smiles
from smell_lab.molecular import metrics as M
from smell_lab.molecular.calibration import PlattCalibrator, calibration_report, sigmoid_scores
from smell_lab.molecular.featurize import (
    BUILTIN_NAME,
    BUILTIN_VERSION,
    FEATURE_SETS,
    DescriptorScaler,
    assemble,
    load_or_build_features,
    sha256_file,
)
from smell_lab.molecular.models import MODEL_NAMES, build_model
from smell_lab.molecular.splits import Split, random_split, scaffold_split, split_report
from smell_lab.repro import build_manifest, write_manifest

log = logging.getLogger(__name__)


def audit_dataset(csv: Path, fb, smiles: list[str], Y: np.ndarray, labels: list[str]) -> dict:
    mols = [parse_smiles(s) for s in smiles]
    keys = Counter(fb.scaffold_keys)
    hashes = Counter(fb.graph_hashes)
    prev = Y.sum(0)
    metal = {"Na", "K", "Ca", "Mg", "Al", "Fe", "Zn", "Co", "Cr", "Cu", "Ti", "V", "Bi", "Si", "He"}
    return {
        "dataset_sha256": sha256_file(csv), "expected_sha256": C.DATASET_SHA256,
        "sha256_matches_expected": sha256_file(csv) == C.DATASET_SHA256,
        "n_rows": len(smiles), "n_labels": len(labels), "label_values": sorted(set(np.unique(Y).tolist())),
        "missing_smiles": int(sum(1 for s in smiles if not isinstance(s, str) or not s.strip())),
        "parse_failures_builtin_parser": int((~fb.valid).sum()),
        "exact_duplicate_smiles": int(len(smiles) - len(set(smiles))),
        "duplicate_graph_hashes_(WL, not_canonical_SMILES)": int(sum(v - 1 for v in hashes.values() if v > 1)),
        "multi_component_structures": int(sum(1 for m in mols if len(m.components()) > 1)),
        "structures_with_metal_or_inorganic_atoms": int(sum(1 for m in mols if any(a.symbol in metal for a in m.atoms))),
        "molecules_with_zero_labels": int((Y.sum(1) == 0).sum()),
        "labels_per_molecule": {"mean": float(Y.sum(1).mean()), "median": float(np.median(Y.sum(1))), "max": int(Y.sum(1).max())},
        "label_prevalence": {"min": [labels[int(prev.ravel().argmin(axis=0))], int(prev.min())],
                             "max": [labels[int(prev.ravel().argmax(axis=0))], int(prev.max())],
                             "labels_with_<50_positives": int((prev < 50).sum()), "labels_with_<100_positives": int((prev < 100).sum()),
                             "median_positives": float(np.median(prev))},
        "scaffold_groups_(builtin_murcko_style)": {"n_groups": len(keys),
                                                    "acyclic_molecules": int(sum(v for k, v in keys.items() if k.startswith("ACYC"))),
                                                    "acyclic_signature_groups": int(sum(1 for k in keys if k.startswith("ACYC"))),
                                                    "singleton_groups": int(sum(1 for v in keys.values() if v == 1)),
                                                    "largest_group_sizes": [v for _, v in keys.most_common(5)]},
        "notes": ["Duplicates are checked by exact SMILES and by Weisfeiler-Lehman graph hash (no RDKit canonicalisation here).",
                  "The dataset contains salts, metal complexes and a noble gas entry ([He]); they are kept (not silently removed) and counted above."],
    }


def _eval_config(Y, split: Split, S_val, S_test, train_prev, B: int, seed: int, linear: bool) -> dict:
    Yv, Yt = Y[split.val], Y[split.test]
    out = {"val": M.ranking_summary(Yv, S_val), "test": M.ranking_summary(Yt, S_test)}
    out["test_ci95"] = M.half_sample_ci(Yt, S_test, B=B, seed=seed)
    out["test_topk"] = M.topk_retrieval(Yt, S_test)
    thr = M.pick_global_threshold(Yv, S_val)
    tm = M.threshold_metrics(Yt, (S_test >= thr).astype(int))
    tm.pop("per_label")
    out["test_threshold"] = {"threshold_chosen_on_val": thr, **tm}
    if linear:
        t0 = M.threshold_metrics(Yt, (S_test > 0).astype(int))
        t0.pop("per_label")
        out["test_threshold_0_v1_protocol"] = t0
    cal = PlattCalibrator(min_pos=10).fit(S_val, Yv)
    P_test = cal.transform(S_test)
    cal_out = {"platt": calibration_report(Yt, P_test, train_prev), "calibrator": cal.to_dict()}
    if linear:
        cal_out["raw_sigmoid_v1_display"] = calibration_report(Yt, sigmoid_scores(S_test), train_prev)
    out["calibration_test"] = cal_out
    return out


def run_experiments(out_dir: Path = C.MOL_ARTIFACTS, seed: int = C.RANDOM_SEED, B: int = 200,
                    stability_seeds: tuple[int, ...] = (43, 44, 45), n_jobs: int = 1) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    fb, smiles, Y, labels = load_or_build_features(C.RAW_CSV, C.PROCESSED_DIR)
    assert fb.valid.all(), "unparseable molecules present"
    assert Y.shape == (C.EXPECTED_ROWS, C.EXPECTED_LABELS), Y.shape
    audit = audit_dataset(C.RAW_CSV, fb, smiles, Y, labels)
    (out_dir / "dataset_audit.json").write_text(json.dumps(audit, indent=2))

    splits = {"random": random_split(len(Y), seed=seed),
              "scaffold": scaffold_split(fb.scaffold_keys, Y, seed=seed, n_trials=300)}
    tr, te = train_test_split(np.arange(len(Y)), test_size=0.15, random_state=C.RANDOM_SEED)
    empty = np.array([], dtype=int)
    v1 = Split("v1_random_85_15", C.RANDOM_SEED, np.sort(tr), empty, np.sort(te), 1,
               ["exact v1 protocol: sklearn train_test_split(test_size=0.15, random_state=42); no validation set"])
    reports = {k: split_report(s, fb.scaffold_keys, Y, labels, fb.graph_hashes) for k, s in {**splits, "v1_random_85_15": v1}.items()}
    (out_dir / "splits.json").write_text(json.dumps(reports, indent=2))

    results: list[dict] = []
    cache_path = out_dir / "results.partial.json"
    cache: dict = json.loads(cache_path.read_text()) if cache_path.exists() else {}
    for sname, sp in splits.items():
        scaler = DescriptorScaler(fb.desc_names).fit(fb.desc[sp.train])
        train_prev = Y[sp.train].mean(0)
        for fs in FEATURE_SETS:
            Xtr = assemble(fb.bits[sp.train], fb.desc[sp.train], fs, scaler)
            Xva = assemble(fb.bits[sp.val], fb.desc[sp.val], fs, scaler)
            Xte = assemble(fb.bits[sp.test], fb.desc[sp.test], fs, scaler)
            for mname in MODEL_NAMES:
                key = f"{sname}|{fs}|{mname}"
                if key in cache:          # resumable: skip configurations finished before an interruption
                    results.append(cache[key])
                    continue
                t0 = time.time()
                model = build_model(mname, n_jobs=n_jobs, seed=seed).fit(Xtr, Y[sp.train])
                fit_s = time.time() - t0
                S_val, S_test = model.scores(Xva), model.scores(Xte)
                ev = _eval_config(Y, sp, S_val, S_test, train_prev, B, seed, model.kind == "linear")
                results.append({"split": sname, "feature_set": fs, "model": mname, "params": model.params(),
                                "fit_seconds": round(fit_s, 1), **ev})
                cache[key] = results[-1]
                cache_path.write_text(json.dumps(cache))
                log.info("split=%s fs=%s model=%s val_ap=%.4f test_auc=%.4f fit=%.1fs", sname, fs, mname,
                         ev["val"]["ap_macro"], ev["test"]["roc_auc_macro"], fit_s)
        (out_dir / "results.json").write_text(json.dumps(results, indent=2))

    # --- like-for-like reference with the exact v1 protocol (baseline model, builtin features)
    scaler = DescriptorScaler(fb.desc_names).fit(fb.desc[v1.train])
    Xtr = assemble(fb.bits[v1.train], fb.desc[v1.train], "fp+core", scaler)
    Xte = assemble(fb.bits[v1.test], fb.desc[v1.test], "fp+core", scaler)
    m = build_model("lr_balanced", n_jobs=n_jobs, seed=seed).fit(Xtr, Y[v1.train])
    S = m.scores(Xte)
    v1_ref = {"split": "v1_random_85_15", "feature_set": "fp+core", "model": "lr_balanced",
              "test": M.ranking_summary(Y[v1.test], S), "test_ci95": M.half_sample_ci(Y[v1.test], S, B=B, seed=seed),
              "test_threshold_0": {k: v for k, v in M.threshold_metrics(Y[v1.test], (S > 0).astype(int)).items() if k != "per_label"},
              "note": "Same rows and model family as the v1 baseline, but built-in (non-RDKit) features; v1 published AUC macro 0.8284 / micro 0.8875 with RDKit features."}

    # --- seed stability for baseline-analog and every feature set of the best model families
    stability = []
    for s in (seed,) + tuple(stability_seeds):
        for sname in ("random", "scaffold"):
            sp = (random_split(len(Y), seed=s) if sname == "random" else scaffold_split(fb.scaffold_keys, Y, seed=s, n_trials=300))
            scaler = DescriptorScaler(fb.desc_names).fit(fb.desc[sp.train])
            for fs, mname in (("fp+core", "lr_balanced"), ("fp+ext", "extra_trees")):
                Xtr = assemble(fb.bits[sp.train], fb.desc[sp.train], fs, scaler)
                Xte = assemble(fb.bits[sp.test], fb.desc[sp.test], fs, scaler)
                S = build_model(mname, n_jobs=n_jobs, seed=s).fit(Xtr, Y[sp.train]).scores(Xte)
                r = M.ranking_summary(Y[sp.test], S)
                stability.append({"seed": s, "split": sname, "feature_set": fs, "model": mname,
                                  "roc_auc_macro": r["roc_auc_macro"], "ap_macro": r["ap_macro"],
                                  "n_labels_roc_auc_defined": r["n_labels_roc_auc_defined"]})
        log.info("stability seed=%d done", s)

    # --- deployment selection: VALIDATION macro AP on the scaffold split only
    scaf = [r for r in results if r["split"] == "scaffold"]
    best = max(scaf, key=lambda r: r["val"]["ap_macro"])
    bundle = fit_deployment_bundle(fb, smiles, Y, labels, splits["scaffold"], best, seed, n_jobs, out_dir)

    summary = {"v1_protocol_reference": v1_ref, "stability": stability,
               "selected": {k: best[k] for k in ("split", "feature_set", "model", "params")},
               "selection_rule": "highest validation macro average precision on the scaffold split",
               "bundle": bundle, "total_seconds": round(time.time() - t_start, 1)}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    write_manifest(out_dir / "manifest.json", build_manifest(
        task="molecular odor experiments", featurizer=f"{BUILTIN_NAME}@{BUILTIN_VERSION}",
        dataset={"path": str(C.RAW_CSV.relative_to(C.PROJECT_ROOT)), "sha256": audit["dataset_sha256"],
                 "rows": len(Y), "labels": len(labels)},
        seeds={"main": seed, "stability": list(stability_seeds)},
        split_methodology={"random": "70/15/15 permutation", "scaffold": "balanced randomised Murcko-style group split; best of 300 seeded candidates by label coverage (labels only)",
                           "v1_reference": "random 85/15 (sklearn train_test_split, seed 42)"},
        evaluation={"half_sample_B": B, "ci": "95% half-sample (delete-d jackknife, d=n/2) normal interval around the point estimate; molecule-level, ignores scaffold clustering", "selection": summary["selection_rule"]},
        model_grid={"feature_sets": list(FEATURE_SETS), "models": MODEL_NAMES},
        selected=summary["selected"], bundle=bundle))
    return summary


def fit_deployment_bundle(fb, smiles, Y, labels, sp: Split, best: dict, seed: int, n_jobs: int, out_dir: Path) -> dict:
    """Refit the selected configuration on the scaffold TRAIN split and ship exactly that model.

    "What is evaluated is what is shipped": the bundle's reported metrics are the scaffold-test
    numbers of this very model; it never saw validation (calibration/threshold) or test rows.
    """
    fs, mname = best["feature_set"], best["model"]
    scaler = DescriptorScaler(fb.desc_names).fit(fb.desc[sp.train])
    X = {k: assemble(fb.bits[i], fb.desc[i], fs, scaler) for k, i in sp.as_dict().items()}
    model = build_model(mname, n_jobs=n_jobs, seed=seed).fit(X["train"], Y[sp.train])
    S_val, S_test = model.scores(X["val"]), model.scores(X["test"])
    cal = PlattCalibrator(min_pos=10).fit(S_val, Y[sp.val])
    thr = M.pick_global_threshold(Y[sp.val], S_val)
    P_test = cal.transform(S_test)
    cal_rep = calibration_report(Y[sp.test], P_test, Y[sp.train].mean(0))
    # Reference "uncalibrated" output: v1 displayed sigmoid(decision score) for linear models; tree/kNN scores are
    # already vote shares in [0, 1] and are used as-is (applying a sigmoid to them would be a meaningless comparison).
    raw_kind = "sigmoid_of_decision_score" if model.kind == "linear" else "raw_vote_share_clipped_to_[0,1]"
    raw_prob = sigmoid_scores(S_test) if model.kind == "linear" else np.clip(S_test, 0.0, 1.0)
    raw_rep = calibration_report(Y[sp.test], raw_prob, Y[sp.train].mean(0))
    # Aggregate calibration verdict (fixed rule, applied to held-out TEST data only after fitting on VAL):
    # Platt ECE (10 equal-width bins) <= 0.02, Brier skill vs train prevalence > 0, and Brier no worse than raw output.
    verdict = bool(cal_rep["ece_uniform_10bins"] <= 0.02 and cal_rep["brier_skill_vs_prevalence"] > 0
                   and cal_rep["brier_micro"] <= raw_rep["brier_micro"])
    rel = [{"label": labels[l], "mode": cal.mode[l]} for l in range(len(labels))]
    out_dir_models = C.SMELL_MODEL_DIR
    out_dir_models.mkdir(parents=True, exist_ok=True)
    meta = {
        "model_version": C.MODEL_VERSION, "featurizer": f"{BUILTIN_NAME}@{BUILTIN_VERSION}", "feature_set": fs,
        "model": mname, "model_params": model.params(), "n_labels": len(labels), "labels": labels,
        "split": {"strategy": sp.strategy, "seed": sp.seed, "n_train": len(sp.train), "n_val": len(sp.val), "n_test": len(sp.test)},
        "threshold_chosen_on_val": thr, "calibration": {"method": "Platt per label, pooled fallback when <10 val positives",
                                                         **cal.to_dict(), "test_report": cal_rep, "raw_output_kind": raw_kind, "raw_output_test_report": raw_rep,
                                                         "caveat": "aggregate calibration only; labels with <10 validation positives use a pooled calibrator and are individually unverified",
                                                         "outputs_are_calibrated_probabilities": verdict},
        "test_metrics_scaffold": M.ranking_summary(Y[sp.test], S_test),
        "test_ci95": M.half_sample_ci(Y[sp.test], S_test, B=200, seed=seed),
        "random_seed": seed, "trained_on": "scaffold-split TRAIN partition only",
    }
    bundle = {"model": model, "scaler": scaler, "calibrator": cal, "labels": labels, "feature_set": fs,
              "featurizer": meta["featurizer"], "threshold": thr, "meta": meta}
    path = out_dir_models / "bundle.joblib"
    joblib.dump(bundle, path, compress=("zlib", 6))
    (out_dir_models / "metadata.json").write_text(json.dumps({k: v for k, v in meta.items() if k != "labels"}, indent=2))
    (out_dir_models / "labels.json").write_text(json.dumps(labels, indent=2))
    pl = M.per_label_table(Y[sp.test], S_test, labels)
    for row, c in zip(pl, rel):
        row["calibration_mode"] = c["mode"]
    (out_dir / "per_label_selected_scaffold_test.json").write_text(json.dumps(pl, indent=2))
    # reliability data for the figure
    (out_dir / "reliability_selected.json").write_text(json.dumps({"platt": cal_rep["reliability_nonuniform"],
                                                                    "raw_output": raw_rep["reliability_nonuniform"], "raw_output_kind": raw_kind}, indent=2))
    return {"path": str(path.relative_to(C.PROJECT_ROOT)), "sha256": sha256_file(path), "bytes": path.stat().st_size,
            "outputs_are_calibrated_probabilities": verdict}
