"""Render figures and number-bearing docs from artifacts/ (single source of truth).

Usage:  python scripts/make_reports.py [--out DIR]
Writes: <out>/docs/EVALUATION_REPORT.md, MODEL_CARD.md, DATASET.md, EXPERIMENTS.md, plus README.md,
        ARCHITECTURE.md, LIMITATIONS.md, HARDWARE_GUIDE.md, ENGINEERING_DECISIONS.md from docs/templates/*.tpl,
        and figures in <out>/docs/img/.
No metric is typed by hand anywhere: templates use {{placeholders}} resolved from the JSON artifacts.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from smell_lab import config as C  # noqa: E402

J = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
f3 = lambda x: f"{x:.3f}"  # noqa: E731
f4 = lambda x: f"{x:.4f}"  # noqa: E731
pct = lambda x: f"{100 * x:.1f}%"  # noqa: E731


def md_table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def load_all() -> dict:
    d = {"res": J(C.MOL_ARTIFACTS / "results.json"), "summ": J(C.MOL_ARTIFACTS / "summary.json"),
         "audit": J(C.MOL_ARTIFACTS / "dataset_audit.json"), "splits": J(C.MOL_ARTIFACTS / "splits.json"),
         "meta": J(C.SMELL_MODEL_DIR / "metadata.json"), "perlabel": J(C.MOL_ARTIFACTS / "per_label_selected_scaffold_test.json"),
         "mman": J(C.MOL_ARTIFACTS / "manifest.json"), "nres": J(C.NOSE_ARTIFACTS / "results.json"),
         "nsum": J(C.NOSE_ARTIFACTS / "summary.json"), "nmeta": J(C.NOSE_MODEL_DIR / "metadata.json"),
         "nman": J(C.NOSE_ARTIFACTS / "manifest.json"),
         "v1m": J(ROOT / "legacy/ai-smell-lab-1.0/models/smell_model/metadata.json"),
         "v1n": J(ROOT / "legacy/ai-smell-lab-1.0/models/nose_metadata.json")}
    om = C.ARTIFACTS_DIR / "odormap" / "odor_map_summary.json"
    d["odor"] = J(om) if om.exists() else None
    d["sur"] = None
    return d


def find(res, split, fs, model):
    return next(r for r in res if r["split"] == split and r["feature_set"] == fs and r["model"] == model)


def flat_values(d: dict) -> dict[str, str]:
    res, s, meta = d["res"], d["summ"], d["meta"]
    sel = s["selected"]
    scaf = find(res, "scaffold", sel["feature_set"], sel["model"])
    rand = find(res, "random", sel["feature_set"], sel["model"])
    base_s, base_r = find(res, "scaffold", "fp+core", "lr_balanced"), find(res, "random", "fp+core", "lr_balanced")
    v1ref = s["v1_protocol_reference"]
    ci = lambda r, k: f"{f3(r['test_ci95'][k]['low'])}-{f3(r['test_ci95'][k]['high'])}"  # noqa: E731
    V = {
        "model_version": meta["model_version"], "sel_model": sel["model"], "sel_fs": sel["feature_set"],
        "featurizer": meta["featurizer"], "dataset_sha": d["audit"]["dataset_sha256"], "n_rows": str(d["audit"]["n_rows"]),
        "n_labels": str(d["audit"]["n_labels"]),
        "sel_scaf_auc_macro": f4(scaf["test"]["roc_auc_macro"]), "sel_scaf_auc_micro": f4(scaf["test"]["roc_auc_micro"]),
        "sel_scaf_ap_macro": f4(scaf["test"]["ap_macro"]), "sel_scaf_ap_micro": f4(scaf["test"]["ap_micro"]),
        "sel_scaf_auc_macro_ci": ci(scaf, "roc_auc_macro"), "sel_scaf_ap_macro_ci": ci(scaf, "ap_macro"),
        "sel_rand_auc_macro": f4(rand["test"]["roc_auc_macro"]), "sel_rand_ap_macro": f4(rand["test"]["ap_macro"]),
        "sel_rand_auc_micro": f4(rand["test"]["roc_auc_micro"]),
        "sel_gap_auc_macro": f3(rand["test"]["roc_auc_macro"] - scaf["test"]["roc_auc_macro"]),
        "sel_gap_ap_macro": f3(rand["test"]["ap_macro"] - scaf["test"]["ap_macro"]),
        "base_scaf_auc_macro": f4(base_s["test"]["roc_auc_macro"]), "base_scaf_ap_macro": f4(base_s["test"]["ap_macro"]),
        "base_rand_auc_macro": f4(base_r["test"]["roc_auc_macro"]), "base_rand_ap_macro": f4(base_r["test"]["ap_macro"]),
        "base_gap_auc_macro": f3(base_r["test"]["roc_auc_macro"] - base_s["test"]["roc_auc_macro"]),
        "improve_scaf_auc_macro": f3(scaf["test"]["roc_auc_macro"] - base_s["test"]["roc_auc_macro"]),
        "improve_scaf_ap_macro": f3(scaf["test"]["ap_macro"] - base_s["test"]["ap_macro"]),
        "v1_pub_auc_macro": f4(d["v1m"]["roc_auc_macro"]), "v1_pub_auc_micro": f4(d["v1m"]["roc_auc_micro"]),
        "v1_pub_ap_macro_subsampled": f4(d["v1m"]["pr_auc_macro_subsampled"]),
        "v1_pub_n_test": str(d["v1m"]["n_test"]),
        "v1ref_auc_macro": f4(v1ref["test"]["roc_auc_macro"]), "v1ref_auc_micro": f4(v1ref["test"]["roc_auc_micro"]),
        "v1ref_ap_macro": f4(v1ref["test"]["ap_macro"]),
        "v1_nose_acc": f4(d["v1n"]["accuracy"]), "v1_nose_f1": f4(d["v1n"]["macro_f1"]),
        "cal_ece": f4(meta["calibration"]["test_report"]["ece_uniform_10bins"]),
        "cal_brier": f4(meta["calibration"]["test_report"]["brier_micro"]),
        "cal_skill": f3(meta["calibration"]["test_report"]["brier_skill_vs_prevalence"]),
        "cal_raw_ece": f4(meta["calibration"]["raw_output_test_report"]["ece_uniform_10bins"]),
        "cal_raw_brier": f4(meta["calibration"]["raw_output_test_report"]["brier_micro"]),
        "cal_flag": "yes (aggregate)" if meta["calibration"]["outputs_are_calibrated_probabilities"] else "no",
        "cal_n_pooled": str(meta["calibration"]["n_pooled"]), "cal_n_per_label": str(meta["calibration"]["n_per_label"]),
        "n_train": str(meta["split"]["n_train"]), "n_val": str(meta["split"]["n_val"]), "n_test": str(meta["split"]["n_test"]),
        "bundle_sha": s["bundle"]["sha256"], "bundle_mb": f"{s['bundle']['bytes'] / 1e6:.1f}",
        "n_multi_component": str(d["audit"]["multi_component_structures"]), "n_inorganic": str(d["audit"]["structures_with_metal_or_inorganic_atoms"]),
        "n_dup_hash": str(d["audit"]["duplicate_graph_hashes_(WL, not_canonical_SMILES)"]),
        "label_min": f"{d['audit']['label_prevalence']['min'][0]} ({d['audit']['label_prevalence']['min'][1]})",
        "label_max": f"{d['audit']['label_prevalence']['max'][0]} ({d['audit']['label_prevalence']['max'][1]})",
        "labels_lt50": str(d["audit"]["label_prevalence"]["labels_with_<50_positives"]),
        "labels_lt100": str(d["audit"]["label_prevalence"]["labels_with_<100_positives"]),
        "scaf_groups": str(d["audit"]["scaffold_groups_(builtin_murcko_style)"]["n_groups"]),
        "acyclic_mols": str(d["audit"]["scaffold_groups_(builtin_murcko_style)"]["acyclic_molecules"]),
        "split_test_in_train_random": pct(d["splits"]["random"]["test_molecules_whose_group_is_in_train_fraction"]),
        "split_test_in_train_scaffold": pct(d["splits"]["scaffold"]["test_molecules_whose_group_is_in_train_fraction"]),
        "topk_hit1": f3(scaf["test_topk"]["hit@1"]), "topk_hit5": f3(scaf["test_topk"]["hit@5"]), "topk_prec5": f3(scaf["test_topk"]["precision@5"]),
        "topk_rec5": f3(scaf["test_topk"]["recall@5"]), "thr_f1_micro": f3(scaf["test_threshold"]["f1_micro"]),
        "thr_prec_micro": f3(scaf["test_threshold"]["precision_micro"]), "thr_rec_micro": f3(scaf["test_threshold"]["recall_micro"]),
        "thr_f1_macro": f3(scaf["test_threshold"]["f1_macro"]),
    }
    # e-nose
    nres, nsum = d["nres"], d["nsum"]
    nsel = nsum["selected"]
    ne = next(r for r in nres if r["regime"] == "randomized" and r["classifier"] == nsel["classifier"] and r["uses_humidity_reading"] == nsel["uses_humidity_reading"])
    rf_n = next(r for r in nres if r["regime"] == "narrow" and r["classifier"] == "rf_v1_config" and not r["uses_humidity_reading"])
    rf_r = next(r for r in nres if r["regime"] == "randomized" and r["classifier"] == "rf_v1_config" and not r["uses_humidity_reading"])
    V.update({"nose_sel": nsel["classifier"], "nose_val_f1": f3(ne["val_standard"]["macro_f1"]),
              "nose_std_acc": f3(ne["scenarios"]["standard"]["accuracy"]), "nose_std_f1": f3(ne["scenarios"]["standard"]["macro_f1"]),
              "nose_std_ci": f"{f3(ne['scenarios']['standard']['accuracy_ci95'][0])}-{f3(ne['scenarios']['standard']['accuracy_ci95'][1])}",
              "nose_narrow_rf_v1like_acc": f3(rf_n["scenarios"]["v1_like_conditions"]["accuracy"]),
              "nose_narrow_rf_std_acc": f3(rf_n["scenarios"]["standard"]["accuracy"]),
              "nose_rand_rf_v1like_acc": f3(rf_r["scenarios"]["v1_like_conditions"]["accuracy"]),
              "nose_rand_rf_std_acc": f3(rf_r["scenarios"]["standard"]["accuracy"]),
              "nose_sniff1": f3(nsum["sniff_averaging_selected"]["1"]["accuracy"]), "nose_sniff5": f3(nsum["sniff_averaging_selected"]["5"]["accuracy"]),
              "nose_sniff10": f3(nsum["sniff_averaging_selected"]["10"]["accuracy"]),
              "nose_worst_scenario": min(((k, v["accuracy"]) for k, v in ne["scenarios"].items() if "accuracy" in v), key=lambda kv: kv[1])[0],
              "nose_worst_acc": f3(min(v["accuracy"] for k, v in ne["scenarios"].items() if "accuracy" in v)),
              "nose_novel_reject": pct(ne["scenarios"]["novel_mixtures"]["abstention"]["0.05"]["correct_rejection_rate"]),
              "nose_ood_reject": pct(ne["scenarios"]["out_of_distribution"]["abstention"]["0.05"]["correct_rejection_rate"]),
              "nose_frr": pct(ne["scenarios"]["standard"]["abstention"]["0.05"]["false_rejection_rate"]),
              "nose_bundle_sha": nsum["bundle"]["sha256"]})
    import ast

    from smell_lab.chem.descriptors import EXT_NAMES
    sums = {l.split()[1]: l.split()[0] for l in (ROOT / "legacy" / "BASELINE_CHECKSUMS.sha256").read_text(encoding="utf-8").splitlines() if l.strip()}
    V["v1_nose_sha"] = sums["./models/nose_classifier.joblib"]
    V["v1_smell_sha"] = sums["./models/smell_model/smell_baseline.joblib"]
    V["v1_n_files"] = str(len(sums))
    V["v1_pytest_functions"] = str(sum(1 for f in (ROOT / "legacy/ai-smell-lab-1.0/tests").glob("test_*.py")
                                       for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")))
    V["n_descriptors"] = str(len(EXT_NAMES))
    V["n_grid_configs"] = str(len(res))
    tr = ROOT / "artifacts" / "test_results.json"
    t = J(tr) if tr.exists() else {}
    V["n_tests_passed"] = str(t.get("passed", "n/a")); V["n_tests_failed"] = str(t.get("failed", "n/a")); V["n_tests_skipped"] = str(t.get("skipped", "n/a"))
    vf = ROOT / "artifacts" / "verification_2_1.json"
    v21 = J(vf) if vf.exists() else {}
    def cnt(key: str, field: str) -> str:
        return str((v21.get(key) or {}).get(field, "n/a"))
    for key in ("py_core", "py_api", "unit", "e2e"):
        for field in ("passed", "failed", "skipped"):
            V[f"v21_{key}_{field}"] = cnt(key, field)
    V["v21_typecheck"] = "passed" if (v21.get("typecheck") or {}).get("ok") else "n/a"
    V["v21_lint"] = "passed" if (v21.get("lint") or {}).get("ok") else "n/a"
    V["v21_node"] = str((v21.get("environment") or {}).get("node", "n/a"))
    V["v21_chromium"] = str((v21.get("environment") or {}).get("chromium", "n/a"))
    V["v21_recorded"] = str(v21.get("recorded_utc", "n/a"))
    ta = ROOT / "artifacts" / "test_app_output.txt"
    V["test_app_line"] = next((l for l in reversed(ta.read_text(encoding="utf-8").splitlines()) if "checks passed" in l), "not run") if ta.exists() else "not run"
    V["test_seconds"] = str(t.get("seconds", "n/a"))
    V["sample_predictions"] = sample_predictions_md()
    if d["odor"]:
        V.update({"odor_sp2d": f3(d["odor"]["spearman_2d_distance_vs_label_jaccard"]), "odor_sp20d": f3(d["odor"]["spearman_20d_distance_vs_label_jaccard"]),
                  "odor_sp_tan": f3(d["odor"]["spearman_tanimoto_vs_label_jaccard_(first_5000_pairs)"]),
                  "odor_var2": pct(sum(d["odor"]["explained_variance_ratio_pc1_pc2"]))})
    return V


def sample_predictions_md() -> str:
    """Live predictions from the shipped bundle (offline).  Marks whether each molecule is in the reference set."""
    from smell_lab.molecular.predict import SmellPredictor
    from smell_lab.molecular.similarity import SimilarityIndex

    p, idx = SmellPredictor.load(), SimilarityIndex.from_dataset()
    rows = []
    for name, smi in (("Vanillin", "COc1cc(C=O)ccc1O"), ("Limonene", "CC1=CCC(CC1)C(C)=C"), ("Isoamyl acetate", "CC(C)CCOC(C)=O"),
                      ("Furfuryl mercaptan", "SCc1ccco1"), ("Menthol", "CC(C)C1CCC(C)CC1O"),
                      ("4-Ethylphenyl acetate", "CCc1ccc(OC(C)=O)cc1")):
        res = p.predict(smi)
        in_ref = idx.search(smi, k=1)[0]["tanimoto"] >= 0.9999
        rows.append([name, f"`{smi}`", ", ".join(f"{l} ({v:.2f})" for l, v in res.top(p.labels, 4)), "yes (in-sample)" if in_ref else "no"])
    kind = "calibrated probability" if p.value_kind == "calibrated_probability" else "model score"
    return md_table(["Molecule", "SMILES", f"Top descriptors ({kind})", "In reference set?"], rows)


# ---------------------------------------------------------------------------------------- figures
def make_figures(d: dict, out: Path) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    img = out / "docs" / "img"
    img.mkdir(parents=True, exist_ok=True)
    made = []
    res = d["res"]
    # 1 random vs scaffold
    models = ["lr_balanced", "lr_unweighted", "extra_trees", "random_forest", "tanimoto_knn"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, key, title in ((axes[0], "roc_auc_macro", "Macro ROC-AUC"), (axes[1], "ap_macro", "Macro average precision")):
        x = np.arange(len(models))
        for off, split in ((-0.2, "random"), (0.2, "scaffold")):
            vals, lo, hi = [], [], []
            for m in models:
                r = find(res, split, "fp+ext", m)
                vals.append(r["test"][key]); lo.append(max(r["test"][key] - r["test_ci95"][key]["low"], 0.0)); hi.append(max(r["test_ci95"][key]["high"] - r["test"][key], 0.0))
            ax.bar(x + off, vals, 0.38, yerr=[lo, hi], capsize=2, label=split)
        ax.set_xticks(x); ax.set_xticklabels(models, rotation=25, ha="right"); ax.set_title(title + " (test, fp+ext, 95% CI)"); ax.legend()
    fig.tight_layout(); fig.savefig(img / "random_vs_scaffold.png", dpi=130); plt.close(fig); made.append("random_vs_scaffold.png")
    # 2 reliability
    rel = J(C.MOL_ARTIFACTS / "reliability_selected.json")
    fig, ax = plt.subplots(figsize=(4.8, 4.8))
    for key, lab in (("platt", "after Platt calibration"), ("raw_output", "raw model output")):
        ax.plot([b["mean_predicted"] for b in rel[key]], [b["observed_rate"] for b in rel[key]], "o-", label=lab)
    ax.plot([0, 1], [0, 1], "k--", lw=0.8); ax.set_xlabel("mean predicted"); ax.set_ylabel("observed frequency")
    ax.set_title("Reliability (scaffold test, non-uniform bins)"); ax.legend(fontsize=8); fig.tight_layout()
    fig.savefig(img / "reliability.png", dpi=130); plt.close(fig); made.append("reliability.png")
    # 3 e-nose scenarios heatmap
    nres = d["nres"]
    scen = [k for k, v in nres[0]["scenarios"].items() if "accuracy" in v]
    names = [f"{e['regime'][:4]}:{e['classifier']}{'+hum' if e['uses_humidity_reading'] else ''}" for e in nres]
    M = np.array([[e["scenarios"][s]["accuracy"] for s in scen] for e in nres])
    fig, ax = plt.subplots(figsize=(9, 5.5))
    im = ax.imshow(M, vmin=0.2, vmax=1.0, cmap="viridis")
    ax.set_xticks(range(len(scen))); ax.set_xticklabels(scen, rotation=30, ha="right"); ax.set_yticks(range(len(names))); ax.set_yticklabels(names, fontsize=8)
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", color="w" if M[i, j] < 0.65 else "k", fontsize=7)
    ax.set_title("E-nose accuracy by training regime / classifier / SIMULATED scenario"); fig.colorbar(im); fig.tight_layout()
    fig.savefig(img / "enose_scenarios.png", dpi=130); plt.close(fig); made.append("enose_scenarios.png")
    # 4 confusion
    cm = d["nsum"]["selected_confusion_matrix_standard"]
    fig, ax = plt.subplots(figsize=(5, 4.4)); A = np.array(cm["matrix"])
    ax.imshow(A, cmap="Blues"); ax.set_xticks(range(6)); ax.set_xticklabels(cm["labels"], rotation=40, ha="right"); ax.set_yticks(range(6)); ax.set_yticklabels(cm["labels"])
    for i in range(6):
        for j in range(6):
            ax.text(j, i, A[i, j], ha="center", va="center", color="w" if A[i, j] > A.max() / 2 else "k")
    ax.set_title("E-nose confusion (standard simulated scenario)"); ax.set_xlabel("predicted"); ax.set_ylabel("true"); fig.tight_layout()
    fig.savefig(img / "enose_confusion.png", dpi=130); plt.close(fig); made.append("enose_confusion.png")
    # 5 abstention
    nsel = d["nsum"]["selected"]
    ne = next(r for r in nres if r["regime"] == "randomized" and r["classifier"] == nsel["classifier"] and r["uses_humidity_reading"] == nsel["uses_humidity_reading"])
    ks = ["0.01", "0.05", "0.1"]
    fig, ax = plt.subplots(figsize=(6, 3.8))
    for lab, vals in (("false rejection (known, standard)", [ne["scenarios"]["standard"]["abstention"][k]["false_rejection_rate"] for k in ks]),
                      ("correct rejection: novel mixtures", [ne["scenarios"]["novel_mixtures"]["abstention"][k]["correct_rejection_rate"] for k in ks]),
                      ("correct rejection: OOD compounds", [ne["scenarios"]["out_of_distribution"]["abstention"][k]["correct_rejection_rate"] for k in ks])):
        ax.plot([float(k) for k in ks], vals, "o-", label=lab)
    ax.set_xlabel("validation false-rejection budget"); ax.set_ylabel("rate"); ax.legend(fontsize=8); ax.set_title("Abstention behaviour (simulated)"); fig.tight_layout()
    fig.savefig(img / "enose_abstention.png", dpi=130); plt.close(fig); made.append("enose_abstention.png")
    # 6 odor map
    om = C.ARTIFACTS_DIR / "odormap" / "odor_map.csv"
    if om.exists():
        import pandas as pd
        df = pd.read_csv(om)
        fig, ax = plt.subplots(figsize=(6.5, 5))
        ax.scatter(df.pc1, df.pc2, c=df.cluster, s=4, cmap="tab20", alpha=0.6)
        ax.set_title("PCA of circular fingerprints (colour = k-means cluster)\nproximity is NOT odor similarity", fontsize=9)
        fig.tight_layout(); fig.savefig(img / "odor_map.png", dpi=130); plt.close(fig); made.append("odor_map.png")
    return made


# ---------------------------------------------------------------------------------------- generated docs
def evaluation_report(d: dict, V: dict) -> str:
    res, s = d["res"], d["summ"]
    L = ["# Evaluation report", "", "_Generated by `scripts/make_reports.py` from `artifacts/`. Do not edit by hand; re-run the script._", "",
         "All molecular numbers below use the **built-in (non-RDKit) featurizer** "
         f"`{V['featurizer']}`. They are not RDKit Morgan results and not OpenPOM MPNN results.", ""]
    L += ["## 1. Headline (scaffold split, held-out test)", "",
          md_table(["Quantity", "Value"], [
              ["Deployed model", f"`{V['sel_model']}` on `{V['sel_fs']}` (selected by validation macro AP)"],
              ["Macro ROC-AUC", f"{V['sel_scaf_auc_macro']} (95% CI {V['sel_scaf_auc_macro_ci']})"],
              ["Micro ROC-AUC", V["sel_scaf_auc_micro"]],
              ["Macro average precision (all eligible labels)", f"{V['sel_scaf_ap_macro']} (95% CI {V['sel_scaf_ap_macro_ci']})"],
              ["Micro average precision", V["sel_scaf_ap_micro"]],
              ["Same model, random split (leaky)", f"macro ROC-AUC {V['sel_rand_auc_macro']}, macro AP {V['sel_rand_ap_macro']}"],
              ["Random-minus-scaffold gap (deployed model)", f"{V['sel_gap_auc_macro']} macro ROC-AUC, {V['sel_gap_ap_macro']} macro AP"],
              ["v1 baseline family (LR balanced, fp+core), scaffold", f"macro ROC-AUC {V['base_scaf_auc_macro']}, macro AP {V['base_scaf_ap_macro']}"],
              ["Improvement over v1 baseline family, same protocol", f"+{V['improve_scaf_auc_macro']} macro ROC-AUC, +{V['improve_scaf_ap_macro']} macro AP"]]), ""]
    L += ["## 2. Protocols are reported separately (never mixed)", "",
          md_table(["Protocol", "Features", "Split", "Macro ROC-AUC", "Micro ROC-AUC", "Macro AP"], [
              ["A. v1 as published", "RDKit Morgan 2048 + 8 descriptors", f"random 85/15 (test n={V['v1_pub_n_test']})", V["v1_pub_auc_macro"], V["v1_pub_auc_micro"], f"{V['v1_pub_ap_macro_subsampled']} (computed on every 2nd label only)"],
              ["B. v1 protocol re-run", "built-in ECFP-style + core descriptors", "random 85/15, same rows", V["v1ref_auc_macro"], V["v1ref_auc_micro"], f"{V['v1ref_ap_macro']} (all eligible labels)"],
              ["C. random 70/15/15", "built-in, baseline family", "random", V["base_rand_auc_macro"], "-", V["base_rand_ap_macro"]],
              ["D. scaffold 70/15/15", "built-in, baseline family", "scaffold", V["base_scaf_auc_macro"], "-", V["base_scaf_ap_macro"]]]), "",
          "The v1 macro AP (0.2939) was computed on every second eligible label (`present[::2]`); it is **not comparable** with the all-label AP in rows B-D. "
          "Protocol B is the like-for-like check of how the built-in featurizer compares with RDKit features on the v1 split; it makes no claim about RDKit features in the 2.0 grid.", ""]
    L += ["## 3. Splits", ""]
    rows = []
    for k in ("random", "scaffold"):
        r = d["splits"][k]
        rows.append([k, r["n_train"], r["n_val"], r["n_test"], r["group_overlap_counts"]["train&test"], pct(r["test_molecules_whose_group_is_in_train_fraction"]),
                     r["test_molecules_with_identical_graph_in_train_(WL_hash)"], r["label_coverage_labels_with_>=1_positive"]["test"], ", ".join(r["labels_with_zero_test_positives"]) or "none"])
    L += [md_table(["split", "train", "val", "test", "scaffold groups shared train∩test", "test molecules whose scaffold group is in train", "test molecules with identical graph in train", "labels with ≥1 test positive", "labels with 0 test positives (metric undefined)"], rows), "",
          f"Scaffold groups use the built-in Murcko-style framework ({V['scaf_groups']} groups). {V['acyclic_mols']} acyclic molecules have an empty scaffold; they are grouped by a coarse functional signature "
          "(heteroatom counts, C=O and C=C counts) rather than pooled into one group or left as singletons. "
          f"Split selection used labels only (best of 300 seeded candidates by label coverage): {d['splits']['scaffold']['notes'][0]}.", ""]
    for sp in ("scaffold", "random"):
        L += [f"## 4{'a' if sp == 'scaffold' else 'b'}. Model grid - {sp} split (test)", ""]
        rows = []
        for r in sorted([x for x in res if x["split"] == sp], key=lambda x: (x["feature_set"], x["model"])):
            t, c = r["test"], r["test_ci95"]
            rows.append([r["feature_set"], r["model"], f4(r["val"]["ap_macro"]), f4(t["roc_auc_macro"]), f"{f3(c['roc_auc_macro']['low'])}-{f3(c['roc_auc_macro']['high'])}", f4(t["roc_auc_micro"]),
                         f4(t["ap_macro"]), f"{f3(c['ap_macro']['low'])}-{f3(c['ap_macro']['high'])}", f4(t["ap_micro"]), f3(r["test_threshold"]["f1_micro"]), r["fit_seconds"]])
        L += [md_table(["features", "model", "val macro AP", "macro ROC-AUC", "95% CI", "micro ROC-AUC", "macro AP", "95% CI", "micro AP", "micro-F1 @ val-chosen threshold", "fit s"], rows), ""]
    L += ["Intervals: 95% normal-approximation intervals around the point estimate, using the standard deviation across 200 random half-samples of the test molecules (delete-d jackknife, d = n/2). "
          "The ordinary bootstrap was tried first and rejected: resampling with replacement duplicates molecules and biases average precision upward, so strongly that for several configurations the entire bootstrap distribution lay above the point estimate (degenerate intervals). "
          "All intervals here ignore scaffold clustering of the test set, so they are likely somewhat optimistic.", ""]
    L += ["`tanimoto_knn` uses fingerprint bits only, so its rows are identical across feature sets. Gradient-boosted trees were **not evaluated**: one model per label (138) on one CPU core was judged too costly for the expected gain, and no GBM library is a dependency.", ""]
    L += ["## 5. Feature ablation (scaffold test macro ROC-AUC / macro AP)", ""]
    rows = []
    for m in ("lr_balanced", "lr_unweighted", "extra_trees", "random_forest"):
        rows.append([m] + [f"{f4(find(res, 'scaffold', fs, m)['test']['roc_auc_macro'])} / {f4(find(res, 'scaffold', fs, m)['test']['ap_macro'])}" for fs in ("fp", "fp+core", "fp+ext")])
    L += [md_table(["model", "fp", "fp+core", "fp+ext"], rows), "",
          "`fp+core` = 8 graph descriptors; `fp+ext` adds fraction sp3, carbon fraction, bond/halogen/heteroatom counts, 17 functional-group indicators. Crippen logP and Ertl TPSA are not available in the built-in back-end; the optional RDKit back-end is where they would be evaluated. "
          "Differences smaller than the bootstrap intervals above should not be read as real.", ""]
    L += ["## 6. Seed stability (4 seeds: 42-45; split re-drawn per seed)", ""]
    g = defaultdict(list)
    for x in s["stability"]:
        g[(x["split"], x["feature_set"], x["model"])].append((x["roc_auc_macro"], x["ap_macro"]))
    rows = [[k[0], k[1], k[2], f"{np.mean([a for a, _ in v]):.4f} ± {np.std([a for a, _ in v], ddof=1):.4f}", f"{np.mean([b for _, b in v]):.4f} ± {np.std([b for _, b in v], ddof=1):.4f}", len(v)] for k, v in sorted(g.items())]
    L += [md_table(["split", "features", "model", "macro ROC-AUC mean ± sd", "macro AP mean ± sd", "n seeds"], rows), ""]
    sel = find(res, "scaffold", V["sel_fs"], V["sel_model"])
    L += ["## 7. Thresholded and retrieval metrics (deployed model, scaffold test)", "",
          md_table(["Metric", "Value"], [["Global threshold (chosen on validation)", f4(sel["test_threshold"]["threshold_chosen_on_val"])], ["Micro precision / recall / F1", f"{V['thr_prec_micro']} / {V['thr_rec_micro']} / {V['thr_f1_micro']}"],
                                         ["Macro F1 (labels with ≥1 true positive)", V["thr_f1_macro"]], ["Confusion totals (TP/FP/FN/TN)", "{tp}/{fp}/{fn}/{tn}".format(**sel["test_threshold"]["confusion_totals"])],
                                         ["Labels never predicted at this threshold", sel["test_threshold"]["n_labels_never_predicted"]],
                                         ["Top-k: hit@1 / hit@5", f"{V['topk_hit1']} / {V['topk_hit5']}"], ["precision@5 / recall@5", f"{V['topk_prec5']} / {V['topk_rec5']}"],
                                         ["Mean reciprocal rank of first true label", f3(sel["test_topk"]["mrr_first_true_label"])]]), ""]
    L += ["## 8. Calibration (deployed model, scaffold test; Platt fitted on validation)", "",
          md_table(["", "Brier (micro)", "ECE (10 uniform bins)", "ECE (9 non-uniform bins)"], [
              ["raw model output", V["cal_raw_brier"], V["cal_raw_ece"], f4(d["meta"]["calibration"]["raw_output_test_report"]["ece_nonuniform_9bins"])],
              ["after Platt", V["cal_brier"], V["cal_ece"], f4(d["meta"]["calibration"]["test_report"]["ece_nonuniform_9bins"])]]), "",
          f"Brier skill vs predicting each label's training prevalence: {V['cal_skill']}. Aggregate calibration adequate under the pre-set rule: **{V['cal_flag']}**. "
          f"{V['cal_n_per_label']} labels have their own calibrator; {V['cal_n_pooled']} rare labels (<10 validation positives) share a pooled calibrator and are marked † in the UI; "
          "their individual calibration is **unverified**. Reliability data: `artifacts/molecular/reliability_selected.json`; figure: `docs/img/reliability.png`.", ""]
    pl = [r for r in d["perlabel"] if r["roc_auc"] is not None and r["support_pos"] >= 10]
    pl.sort(key=lambda r: -r["roc_auc"])
    L += ["## 9. Per-label (scaffold test; labels with ≥10 test positives)", "",
          "Best 8: " + ", ".join(f"{r['label']} ({r['roc_auc']:.2f}, n={r['support_pos']})" for r in pl[:8]), "",
          "Worst 8: " + ", ".join(f"{r['label']} ({r['roc_auc']:.2f}, n={r['support_pos']})" for r in pl[-8:]), "",
          f"Undefined (no positives or negatives in test): {', '.join(r['label'] for r in d['perlabel'] if r['roc_auc'] is None) or 'none'}. Full table: `artifacts/molecular/per_label_selected_scaffold_test.json`.", ""]
    # e-nose
    nres, nsum = d["nres"], d["nsum"]
    scen = [k for k, v in nres[0]["scenarios"].items() if "accuracy" in v]
    L += ["## 10. Electronic nose - SIMULATED stress tests", "",
          "Everything here is simulated; nothing is measured sensor data. Test scenarios are generated from RNG streams disjoint from training/validation, and are never used for fitting, model selection or thresholds.", "",
          "### Accuracy by training regime, classifier and scenario", ""]
    rows = []
    for e in nres:
        rows.append([e["regime"], e["classifier"] + ("+hum" if e["uses_humidity_reading"] else "")] + [f3(e["scenarios"][k]["accuracy"]) for k in scen] + [f3(e["val_standard"]["macro_f1"])])
    L += [md_table(["regime", "classifier"] + scen + ["val macro-F1"], rows), ""]
    nsel = nsum["selected"]
    ne = next(r for r in nres if r["regime"] == "randomized" and r["classifier"] == nsel["classifier"] and r["uses_humidity_reading"] == nsel["uses_humidity_reading"])
    L += [f"### Selected classifier: `{nsel['classifier']}` (highest validation macro-F1; differences between top classifiers are within sampling error)", "",
          md_table(["scenario", "accuracy (95% CI)", "macro F1", "balanced accuracy"], [[k, f"{f3(ne['scenarios'][k]['accuracy'])} ({f3(ne['scenarios'][k]['accuracy_ci95'][0])}-{f3(ne['scenarios'][k]['accuracy_ci95'][1])})", f3(ne["scenarios"][k]["macro_f1"]), f3(ne["scenarios"][k]["balanced_accuracy"])] for k in scen]), "",
          "Per-class precision/recall (standard scenario): " + "; ".join(f"{c} P={f3(v['precision'])} R={f3(v['recall'])}" for c, v in ne["scenarios"]["standard"]["per_class"].items()), "",
          "![confusion](img/enose_confusion.png)", "", "### Abstention (unknown / insufficient confidence)", "",
          md_table(["val false-rejection budget", "false rejection (known, standard)", "selective accuracy (accepted only)", "correct rejection: novel mixtures", "correct rejection: OOD compounds", "false acceptance: novel", "false acceptance: OOD"],
                   [[k, pct(ne["scenarios"]["standard"]["abstention"][k]["false_rejection_rate"]), f3(ne["scenarios"]["standard"]["abstention"][k]["selective_accuracy_accepted_only"]),
                     pct(ne["scenarios"]["novel_mixtures"]["abstention"][k]["correct_rejection_rate"]), pct(ne["scenarios"]["out_of_distribution"]["abstention"][k]["correct_rejection_rate"]),
                     pct(ne["scenarios"]["novel_mixtures"]["abstention"][k]["false_acceptance_rate"]), pct(ne["scenarios"]["out_of_distribution"]["abstention"][k]["false_acceptance_rate"])] for k in ("0.01", "0.05", "0.1")]), "",
          "Thresholds come from validation in-distribution quantiles only. Unknown-class results are a *simulated* experiment, not an experimental validation. Accuracy intervals in this section are percentile bootstrap intervals (1000 resamples; accuracy has no duplication bias), over simulated observations.", "",
          "### Averaging repeated sniffs (selected classifier, standard conditions)", "",
          md_table(["sniffs averaged", "accuracy", "macro F1"], [[k, f3(v["accuracy"]), f3(v["macro_f1"])] for k, v in nsum["sniff_averaging_selected"].items()]), "",
          "Scenario definitions:", ""] + [f"- **{k}**: {v}" for k, v in nsum["scenario_descriptions"].items()] + [""]
    L += ["## 11. Reproduce", "", "```bash", "python -m smell_lab.cli train-molecular   # ~10 min on 1 CPU", "python -m smell_lab.cli train-enose", "python -m smell_lab.cli build-explainer && python -m smell_lab.cli odor-map",
          "python scripts/make_reports.py", "```", "", f"Dataset SHA256 `{V['dataset_sha']}`; molecular bundle SHA256 `{V['bundle_sha']}`; e-nose bundle SHA256 `{V['nose_bundle_sha']}`. "
          f"Environment recorded in `artifacts/*/manifest.json` (Python {d['mman']['python']}, scikit-learn {d['mman']['libraries'].get('scikit-learn')}).", ""]
    return "\n".join(L)


def model_card(d: dict, V: dict) -> str:
    m, nm = d["meta"], d["nmeta"]
    return f"""# Model cards

_Generated from `models/*/metadata.json`; numbers match `docs/EVALUATION_REPORT.md`._

## Molecular odor model (`models/smell_model_v2`)

| | |
|---|---|
| Version | {m['model_version']} |
| Task | multi-label odor-descriptor ranking for a single molecule ({m['n_labels']} OpenPOM descriptors) |
| Featurizer | `{m['featurizer']}` - ECFP-style circular fingerprint (radius 2, 2048 bits, **not** RDKit-compatible) + `{m['feature_set']}` descriptors |
| Estimator | `{m['model']}` {json.dumps(m['model_params'])} |
| Training data | OpenPOM curated set, {V['n_rows']} molecules; scaffold-split train partition only ({V['n_train']} train / {V['n_val']} val / {V['n_test']} test) |
| Selection | highest validation macro average precision over a fixed grid (5 models × 3 feature sets) |
| Scaffold-test macro ROC-AUC | {V['sel_scaf_auc_macro']} (95% CI {V['sel_scaf_auc_macro_ci']}) |
| Scaffold-test macro AP | {V['sel_scaf_ap_macro']} (95% CI {V['sel_scaf_ap_macro_ci']}) |
| Calibration | Platt per label, pooled for {V['cal_n_pooled']} rare labels; aggregate ECE {V['cal_ece']}, Brier {V['cal_brier']}; outputs advertised as calibrated probabilities: {V['cal_flag']} |
| Bundle SHA256 | `{V['bundle_sha']}` |
| Seed | {m['random_seed']} |

**Intended use:** exploring structure-odor associations, ranking candidate descriptors, teaching/portfolio demonstration.
**Not for:** regulatory, safety, allergen or fragrance-formulation decisions; as a substitute for a sensory panel.

**Known limits**
- Trained on crowd-curated odor *annotations* (a few experts/sources per molecule), not measured thresholds or intensities.
- Generalisation to new scaffolds is clearly lower than on a random split (see evaluation report); rare descriptors are weak.
- Predictions for molecules that are in the reference set are in-sample.
- {V['n_multi_component']} multi-component structures and {V['n_inorganic']} structures with metals/inorganic atoms are in the data and kept; the model is not meaningful for them.
- Mixture predictions are an unvalidated weighted average of single-molecule predictions.
- This is a fingerprint baseline; it is **not** the OpenPOM message-passing network and makes no claim to reproduce its benchmark.
- Attribution (see `smell_lab/molecular/explain.py`) describes the model, not chemistry; when the deployed model is non-linear it comes from a linear surrogate of limited fidelity.

## Electronic-nose classifier (`models/nose_v2`) - SIMULATION ONLY

| | |
|---|---|
| Version | {nm['model_version']} (simulator {nm['simulator_version']}) |
| Task | classify an 8-channel *simulated* reading into 6 smell recipes, or abstain |
| Classifier | `{nm['classifier']}`, trained on the domain-randomised regime |
| Validation macro-F1 | {V['nose_val_f1']} |
| Standard simulated scenario accuracy | {V['nose_std_acc']} (95% CI {V['nose_std_ci']}) |
| Worst tested scenario | {V['nose_worst_scenario']}: {V['nose_worst_acc']} |
| Abstention | reject if confidence < τ or novelty > τ; 5% validation false-rejection budget |
| Bundle SHA256 | `{V['nose_bundle_sha']}` |

**What it is not:** a model of a BME688 or any physical sensor. All nuisance parameters (humidity, drift, noise, gain) are assumed values. Accuracy here says nothing about real-world accuracy. Real-sensor classification is disabled until a labelled hardware dataset and a session-held-out evaluation exist (`smell_lab/hardware/readiness.py`).
"""


def dataset_doc(d: dict, V: dict) -> str:
    a = d["audit"]
    return f"""# Dataset

## Source and attribution
- **File:** `data/raw/curated_GS_LF_merged_4983.csv` - the curated OpenPOM dataset (merge of the GoodScents and Leffingwell odor annotations), as supplied in the v1 project. SHA256 `{V['dataset_sha']}` (verified: {a['sha256_matches_expected']}).
- **Columns:** `nonStereoSMILES`, `descriptors` (original semicolon-separated annotation string) and {V['n_labels']} binary odor-descriptor columns. Original labels are preserved untouched.
- **Attribution/licence:** the data comes from the OpenPOM project (Open Principal Odor Map, Lee et al.), which compiles GoodScents and Leffingwell & Associates records. This project did not re-verify the upstream licence terms; **check OpenPOM, GoodScents and Leffingwell terms before redistributing the CSV publicly.** The file is included here only because it was part of the supplied archive.

## Audit (`artifacts/molecular/dataset_audit.json`)
| Check | Result |
|---|---|
| Rows / labels | {a['n_rows']} / {a['n_labels']} |
| Label values | {a['label_values']} |
| Missing SMILES | {a['missing_smiles']} |
| Unparseable by the built-in parser | {a['parse_failures_builtin_parser']} |
| Exact duplicate SMILES | {a['exact_duplicate_smiles']} |
| Duplicate molecular graphs (WL hash; not canonical-SMILES based) | {V['n_dup_hash']} |
| Multi-component structures (salts etc.) | {V['n_multi_component']} |
| Structures with metal / inorganic atoms (incl. a `[He]` entry) | {V['n_inorganic']} |
| Molecules with no label | {a['molecules_with_zero_labels']} |
| Labels per molecule (mean / median / max) | {a['labels_per_molecule']['mean']:.2f} / {a['labels_per_molecule']['median']:.0f} / {a['labels_per_molecule']['max']} |
| Rarest / most common label | {V['label_min']} / {V['label_max']} |
| Labels with <50 / <100 positives | {V['labels_lt50']} / {V['labels_lt100']} |
| Scaffold groups (built-in Murcko-style) | {V['scaf_groups']} ({V['acyclic_mols']} acyclic molecules) |

Stereochemistry is absent from the source SMILES. Imbalance is severe: the median label has {a['label_prevalence']['median_positives']:.0f} positives, which is why per-label metrics are reported with support and undefined cases are listed explicitly.

## Corrections to v1 documentation
v1's `DATASET.md` stated label frequencies from "32 (bergamot) to 388 (oily)". The data show {V['label_min']} to {V['label_max']}; v1's own `data_quality_report.json` agrees with the data. The v1 text was wrong and is superseded by this page.
"""


def experiments_doc(d: dict, V: dict) -> str:
    mm, nm = d["mman"], d["nman"]
    return f"""# Experiments

_Protocol facts are read from `artifacts/*/manifest.json`; results live in `docs/EVALUATION_REPORT.md`._

## Molecular
- **Fixed before any test metric was inspected:** feature sets `fp`, `fp+core`, `fp+ext`; models `lr_balanced` (the v1 configuration), `lr_unweighted`, `extra_trees`, `random_forest`, `tanimoto_knn`; random and scaffold 70/15/15 splits.
- **Leakage controls:** descriptor scaler fitted on train only; global threshold and Platt calibrators fitted on validation only; test touched once per configuration; deployed configuration chosen by *validation* macro AP on the scaffold split; scaffold-split candidates ranked by label coverage (labels only).
- **Seeds:** main {mm['seeds']['main']}; stability {mm['seeds']['stability']}.
- **Intervals:** {mm['evaluation']['ci']}, B={mm['evaluation']['half_sample_B']} half-samples.
- **Library versions:** {json.dumps({k: v for k, v in mm['libraries'].items() if v})}, Python {mm['python']}.
- **Not run:** original OpenPOM MPNN (no verified checkpoint available offline), RDKit features (RDKit not installable in the build sandbox), UMAP (not a dependency), gradient-boosted trees (cost).

## Electronic nose (simulated)
- **Simulator v{nm['simulator']['simulator_version']}** nuisance parameters (all assumed): `{json.dumps(nm['simulator']['config'])}`; narrow (v1-like) regime: `{json.dumps(d['nsum']['narrow_config'])}`.
- **Seeds / streams:** {nm['seeds']}; every test scenario draws its own stream.
- **Sizes per class:** {d['nsum']['sample_counts']}.
- **Regimes:** *narrow* (nominal conditions, emulating v1 training) vs *randomized* (domain randomisation over concentration, mixture ratio, humidity, noise, device gain/baseline, drift, background).
- **Selection:** {d['nsum']['selected']['selection_rule']}.
"""


def render_templates(V: dict, out: Path) -> None:
    tdir = ROOT / "docs" / "templates"
    for tpl in sorted(tdir.glob("*.tpl")):
        text = tpl.read_text(encoding="utf-8")
        missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", text)) - set(V))
        if missing:
            raise KeyError(f"{tpl.name}: unknown placeholders {missing}")
        text = re.sub(r"\{\{(\w+)\}\}", lambda m: V[m.group(1)], text)
        name = tpl.name[:-4]
        if name == "README_2_1.md":
            dest = out / "README.md"
        elif name == "README_2_0.md":
            dest = out / "docs" / name
            text = text.replace("](docs/", "](")          # this copy lives inside docs/
        else:
            dest = out / "docs" / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT))
    a = ap.parse_args(argv)
    out = Path(a.out)
    d = load_all()
    V = flat_values(d)
    docs = out / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    make_figures(d, out)
    (docs / "EVALUATION_REPORT.md").write_text(evaluation_report(d, V), encoding="utf-8")
    (docs / "MODEL_CARD.md").write_text(model_card(d, V), encoding="utf-8")
    (docs / "DATASET.md").write_text(dataset_doc(d, V), encoding="utf-8")
    (docs / "EXPERIMENTS.md").write_text(experiments_doc(d, V), encoding="utf-8")
    render_templates(V, out)
    print("reports written to", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
