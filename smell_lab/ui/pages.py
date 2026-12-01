"""All Streamlit pages.  Every chart/number comes from artifacts or live model output - nothing is hard-coded."""
from __future__ import annotations

import json
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from smell_lab import config as C
from smell_lab.chem.descriptors import functional_groups
from smell_lab.chem.minimol import SmilesError, parse_smiles
from smell_lab.enose.simulator import RANDOMIZED, simulate_recipe
from smell_lab.history import log_run, read_history
from smell_lab.ui import data as D

EXAMPLES = {"Vanillin": "COc1cc(C=O)ccc1O", "Limonene": "CC1=CCC(CC1)C(C)=C", "Isoamyl acetate": "CC(C)CCOC(C)=O",
            "Menthol": "CC(C)C1CCC(C)CC1O", "Guaiacol": "COc1ccccc1O", "Furfuryl mercaptan": "SCc1ccco1"}
CHANNELS = [f"ch{i}" for i in range(1, 9)]
SIM_BANNER = "SIMULATION: synthetic sensor data with assumed parameters - not measured, not a validated BME688/e-nose model."
MISSING = "Model artifacts not found. Run `python -m smell_lab.cli train-molecular` and `train-enose` first."


def _need_models(*names: str) -> bool:
    try:
        if "mol" in names:
            D.predictor()
        if "nose" in names:
            D.nose()
        return True
    except FileNotFoundError:
        st.error(MISSING)
        return False
    except Exception as e:  # incompatible bundle etc.
        st.error(f"Could not load model: {e}")
        return False


def _top_table(p, res, k: int = 10) -> pd.DataFrame:
    kind = "probability (calibrated)" if p.value_kind == "calibrated_probability" else "model score"
    pooled = {l: m for l, m in zip(p.labels, p.b["calibrator"].mode)}
    rows = [{"descriptor": lab + ("" if pooled[lab] == "per_label" else " †"), kind: round(v, 4)} for lab, v in res.top(p.labels, k)]
    return pd.DataFrame(rows)


def _bar(df: pd.DataFrame, x: str, y: str) -> None:
    st.bar_chart(df.set_index(x)[y])


# --------------------------------------------------------------------------------------------- Home
def home() -> None:
    st.title("AI Smell Lab 2.0")
    st.caption("Molecular odor prediction + electronic-nose simulation, with honest evaluation.")
    ok = _need_models("mol", "nose")
    if not ok:
        return
    p, n = D.predictor(), D.nose()
    m = p.meta
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Molecules / descriptors", f"{C.EXPECTED_ROWS:,} / {m['n_labels']}")
    t, ci = m["test_metrics_scaffold"], m["test_ci95"]
    c2.metric("Macro ROC-AUC (scaffold test)", f"{t['roc_auc_macro']:.3f}", help=f"95% CI {ci['roc_auc_macro']['low']:.3f}-{ci['roc_auc_macro']['high']:.3f}")
    c3.metric("Macro avg. precision (scaffold test)", f"{t['ap_macro']:.3f}", help=f"95% CI {ci['ap_macro']['low']:.3f}-{ci['ap_macro']['high']:.3f}")
    c4.metric("Model", f"{m['model']} v{m['model_version']}")
    st.write(f"**Featurizer:** `{m['featurizer']}` · **feature set:** `{m['feature_set']}` · "
             f"**outputs:** {'calibrated probabilities (aggregate)' if p.value_kind == 'calibrated_probability' else 'uncalibrated model scores'}")
    st.info(SIM_BANNER)
    st.write(f"**E-nose model:** `{n.meta['classifier']}` (validation macro-F1 {n.meta['validation']['macro_f1']:.3f}, simulated conditions)")
    st.write("Use the sidebar to run a Sniff, explore molecules, analyse CSV files, build mixtures, or inspect the benchmarks.")


# --------------------------------------------------------------------------------------------- Sniff Lab
def sniff_lab() -> None:
    st.header("Sniff Lab")
    st.warning(SIM_BANNER)
    if not _need_models("mol", "nose"):
        return
    R, p, n = D.recipes(), D.predictor(), D.nose()
    name = st.selectbox("Sample", list(R), index=list(R).index("Coffee") if "Coffee" in R else 0)
    c1, c2 = st.columns(2)
    sniffs = c1.slider("Sniffs averaged", 1, 10, 5)
    seed = int(c2.number_input("Random seed", 0, 10_000, 7))
    r = R[name]
    st.write("**Components:** " + ", ".join(f"{nm} ({w:.0%})" for nm, w in zip(r["names"], r["weights"])))
    if st.button("Run sniff"):
        cfg = replace(RANDOMIZED, n_sniffs=sniffs)
        X, meta = simulate_recipe(r["features"], r["weights"], 1, np.random.default_rng(seed), cfg)
        pred = n.predict(X, meta["humidity_measured"])[0]
        st.session_state["last_sniff"] = {"name": name, "X": X[0].tolist(), "pred": pred, "hum": float(meta["humidity_measured"][0])}
        log_run("sniff", {"sample": name, "sniffs": sniffs, "seed": seed}, {"prediction": pred["prediction"], "confidence_score": pred["confidence_score"]})
    s = st.session_state.get("last_sniff")
    if s and s["name"] == name:
        st.subheader("Sensor readings (simulated)")
        _bar(pd.DataFrame({"channel": CHANNELS, "response": s["X"]}), "channel", "response")
        pr = s["pred"]
        a, b, c = st.columns(3)
        a.metric("E-nose prediction", pr["prediction"])
        b.metric("Confidence score", f"{pr['confidence_score']:.2f}", help="Classifier max-probability; a model score, not a calibrated probability.")
        c.metric("Novelty score", f"{pr['novelty_score']:.1f}")
        if pr["rejected"]:
            st.warning(f"Abstained. Forced choice would have been {pr['forced_choice']}.")
        st.subheader("Molecular predictions for the mixture (weighted average)")
        mix = p.predict_mixture(list(zip(r["smiles"], r["weights"])))
        st.dataframe(pd.DataFrame(mix["top"], columns=["descriptor", "probability (calibrated)" if p.value_kind == "calibrated_probability" else "model score"]).round(4))
        st.caption(mix["caveat"])
        with st.expander("Per-molecule predictions"):
            for nm, smi in zip(r["names"], r["smiles"]):
                st.write(f"**{nm}** `{smi}`")
                st.table(_top_table(p, p.predict(smi), 5))


# --------------------------------------------------------------------------------------------- Molecule Explorer
def molecule_explorer() -> None:
    st.header("Molecule Explorer")
    if not _need_models("mol"):
        return
    p = D.predictor()
    ex = st.selectbox("Example molecule", ["(custom)"] + list(EXAMPLES))
    smi = st.text_input("SMILES", EXAMPLES.get(ex, "COc1cc(C=O)ccc1O"))
    res = p.predict(smi)
    if not res.valid:
        st.error(f"Invalid SMILES: {res.error}")
        return
    mol = parse_smiles(smi)
    left, right = st.columns([1, 2])
    with left:
        img = D.try_depict(smi)
        if img is not None:
            st.image(img)
        else:
            st.caption("Structure depiction needs the optional RDKit package; showing graph properties instead.")
        st.write(f"**Formula** {res.formula} · **MW** {res.mol_weight:.2f}")
        st.write(f"Heavy atoms {mol.n_heavy} · rings {mol.n_rings()} · aromatic rings {mol.n_aromatic_rings()}")
        fg = {k.replace('fg_', ''): v for k, v in functional_groups(mol).items() if v}
        st.write("**Functional groups:** " + (", ".join(f"{k}×{v}" for k, v in fg.items()) or "none detected"))
    with right:
        st.subheader("Predicted odor descriptors")
        tbl = _top_table(p, res, 10)
        st.dataframe(tbl)
        _bar(tbl.rename(columns={tbl.columns[0]: "descriptor"}), "descriptor", tbl.columns[1])
        st.caption("† rare descriptor: pooled calibration (individually unverified). Model outputs are not sensory-panel results."
                   if p.value_kind == "calibrated_probability" else "Scores are NOT validated probabilities.")
    st.subheader("Why? (model attribution)")
    label = st.selectbox("Descriptor to explain", [l for l, _ in res.top(p.labels, 10)])
    try:
        e = D.explainer().explain(smi, label, 8)
        st.write(f"Source: {e['explanation_source']} (agreement with deployed model, mean Spearman {e['surrogate_fidelity_mean_spearman']:.2f})")
        st.dataframe(pd.DataFrame([{"bit": b["bit"], "contribution": round(b["contribution"], 4), "environment": "; ".join(b["environments"][:1])} for b in e["bit_contributions"]]))
        st.info("; ".join(f"**{k.replace('_', ' ')}**: {v}" for k, v in e["disclaimer"].items()))
    except FileNotFoundError:
        st.info("Explanations need the linear surrogate: run `python -m smell_lab.cli build-explainer`.")
    st.subheader("Most similar reference molecules")
    rows = D.sim_index().search(smi, k=5)
    if rows and rows[0]["tanimoto"] >= 0.9999:
        st.info("This structure is in the OpenPOM reference set, so the model may have seen it during training: "
                "its prediction is NOT an independent test. Annotated odors: " + ", ".join(rows[0]["odor_annotations"]))
    st.dataframe(pd.DataFrame([{"SMILES": r["smiles"], "Tanimoto": round(r["tanimoto"], 3), "annotated odors": ", ".join(r["odor_annotations"][:6])} for r in rows]))
    log_run("explore", {"model": p.meta["model"]}, {"top1": res.top(p.labels, 1)[0][0]})


# --------------------------------------------------------------------------------------------- Batch Analyzer
def batch_analyzer() -> None:
    from smell_lab.molecular import batch
    st.header("Batch Analyzer")
    if not _need_models("mol"):
        return
    p = D.predictor()
    st.download_button("Download example CSV", "name,smiles\nvanillin,COc1cc(C=O)ccc1O\nlimonene,CC1=CCC(CC1)C(C)=C\nbad,not-a-smiles\n", "example.csv")
    up = st.file_uploader("CSV with a SMILES column", type=["csv"])
    top_k = st.slider("Top descriptors per molecule", 1, 10, 5)
    full = st.checkbox("Include all 138 descriptor columns", False)
    if up is None:
        st.info(f"Limits: {C.MAX_UPLOAD_BYTES // (1024 * 1024)} MB, {C.MAX_BATCH_ROWS} rows. Uploaded data is processed in memory and not stored.")
        return
    try:
        df, col = batch.read_smiles_csv(up.getvalue())
    except batch.BatchInputError as e:
        st.error(str(e))
        return
    with st.spinner(f"Predicting {len(df)} molecules..."):
        out, summary = batch.analyze(df, col, p, top_k, full)
    a, b, c = st.columns(3)
    a.metric("Rows", summary["n_rows"])
    b.metric("Valid", summary["n_valid"])
    c.metric("Invalid", summary["n_invalid"])
    if summary["n_invalid"]:
        st.warning("Invalid structures (first 50):")
        st.dataframe(pd.DataFrame(summary["invalid_rows"]))
    st.dataframe(out)
    st.download_button("Download results CSV", out.to_csv(index=False), "smell_predictions.csv")
    st.download_button("Download summary JSON", json.dumps(summary, indent=2), "smell_summary.json")
    log_run("batch", {"top_k": top_k}, {k: summary[k] for k in ("n_rows", "n_valid", "n_invalid")})


# --------------------------------------------------------------------------------------------- Mixture Lab
def mixture_lab() -> None:
    from smell_lab.molecular import mixture as MX
    st.header("Mixture Lab")
    st.warning(MX.WEIGHT_NOTE)
    if not _need_models("mol", "nose"):
        return
    p, n = D.predictor(), D.nose()
    if "mix" not in st.session_state:
        st.session_state["mix"] = [["Isoamyl acetate", EXAMPLES["Isoamyl acetate"], 1.0], ["Vanillin", EXAMPLES["Vanillin"], 1.0]]
    mix = st.session_state["mix"]
    c1, c2, c3 = st.columns([2, 3, 1])
    nm = c1.text_input("Name", "Limonene")
    smi = c2.text_input("SMILES to add", EXAMPLES["Limonene"])
    if c3.button("Add") and nm:
        if D.predictor().predict(smi).valid:
            mix.append([nm, smi, 1.0])
        else:
            st.error("Invalid SMILES - not added.")
    for i, row in enumerate(list(mix)):
        a, b, c = st.columns([2, 3, 1])
        a.write(f"**{row[0]}** `{row[1]}`")
        row[2] = b.slider(f"Weight {row[0]}", 0.0, 10.0, float(row[2]), 0.5, key=f"w{i}")
        if c.button("Remove", key=f"rm{i}") and len(mix) > 1:
            mix.pop(i)
            st.rerun()
    try:
        w = MX.normalise([r[2] for r in mix])
    except ValueError as e:
        st.error(str(e))
        return
    st.write("Normalised contributions: " + ", ".join(f"{r[0]} {x:.0%}" for r, x in zip(mix, w)))
    res = p.predict_mixture([(r[1], r[2]) for r in mix])
    st.subheader("Predicted odor profile")
    st.dataframe(pd.DataFrame(res["top"], columns=["descriptor", "probability (calibrated)" if p.value_kind == "calibrated_probability" else "model score"]).round(4))
    st.caption(res["caveat"])
    st.subheader("Simulated sensor readings")
    st.warning(SIM_BANNER)
    seed = int(st.number_input("Seed", 0, 10_000, 0))
    X, h = MX.simulate_mixture_readings([r[1] for r in mix], [r[2] for r in mix], 30, seed)
    _bar(pd.DataFrame({"channel": CHANNELS, "mean response": X.mean(0)}), "channel", "mean response")
    verdicts = pd.Series([o["prediction"] for o in n.predict(X, h)]).value_counts()
    st.write("E-nose verdicts over 30 simulated sniffs:")
    st.table(verdicts.rename("count"))
    if len(mix) >= 2:
        st.subheader(f"Ratio sweep: {mix[0][0]} → {mix[1][0]}")
        sw = MX.ratio_sweep(p, mix[0][1], mix[1][1], 5, 3)
        st.table(pd.DataFrame([{"weight of 2nd": s["weight_b"], "top descriptors": ", ".join(f"{l} ({v:.2f})" for l, v in s["top"])} for s in sw]))
    log_run("mixture", {"n_components": len(mix), "seed": seed}, {"top1": res["top"][0][0]})


# --------------------------------------------------------------------------------------------- Similarity
def similarity() -> None:
    from smell_lab.molecular.similarity import CAVEAT
    st.header("Molecular Similarity")
    smi = st.text_input("Query SMILES", EXAMPLES["Vanillin"])
    k = st.slider("Neighbours", 1, 20, 8)
    try:
        rows = D.sim_index().search(smi, k=k)
    except SmilesError as e:
        st.error(f"Invalid SMILES: {e}")
        return
    st.dataframe(pd.DataFrame([{"SMILES": r["smiles"], "Tanimoto": round(r["tanimoto"], 3), "formula": r["formula"], "MW": r["mol_weight"],
                                "annotated odors": ", ".join(r["odor_annotations"])} for r in rows]))
    st.info(CAVEAT)


# --------------------------------------------------------------------------------------------- Odor map
def odor_map() -> None:
    import matplotlib.pyplot as plt
    st.header("Odor Map")
    d = C.ARTIFACTS_DIR / "odormap"
    s, df = D.read_json(d / "odor_map_summary.json"), (pd.read_csv(d / "odor_map.csv") if (d / "odor_map.csv").exists() else None)
    if s is None or df is None:
        st.info("Run `python -m smell_lab.cli odor-map` first.")
        return
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(df.pc1, df.pc2, c=df.cluster, s=5, cmap="tab20", alpha=0.6)
    ax.set_xlabel(f"PC1 ({s['explained_variance_ratio_pc1_pc2'][0]:.1%} var)")
    ax.set_ylabel(f"PC2 ({s['explained_variance_ratio_pc1_pc2'][1]:.1%} var)")
    st.pyplot(fig)
    st.warning(f"2-D proximity is not odor similarity: Spearman(2-D distance, label Jaccard) = {s['spearman_2d_distance_vs_label_jaccard']:.2f}; "
               f"in 20-D = {s['spearman_20d_distance_vs_label_jaccard']:.2f}.")
    k = st.selectbox("Cluster", [c["cluster"] for c in s["clusters"]])
    c = s["clusters"][int(k)] if int(k) < len(s["clusters"]) else s["clusters"][0]
    st.write(f"Cluster size {c['size']}; enriched descriptors (label, lift, count): {c['enriched_descriptors_(label,lift,count)']}")
    st.caption(f"Method: {s['method']}. UMAP: {s['umap']}.")


# --------------------------------------------------------------------------------------------- Electronic nose
def electronic_nose() -> None:
    st.header("Electronic Nose (simulation)")
    st.warning(SIM_BANNER)
    if not _need_models("nose"):
        return
    R, n = D.recipes(), D.nose()
    preset: dict[str, dict[str, Any]] = {
        "Standard": {}, "Increased noise": {"noise_sigma_range": (0.12, 0.20)},
        "Humidity shift (82-95 %RH)": {"humidity_range": (82.0, 95.0)},
        "Sensor drift": {"drift_scale": 0.08, "drift_time_range": (0.7, 1.0)},
        "Mixture-ratio shift": {"ratio_sigma": 0.8},
    }
    name = st.selectbox("Recipe", list(R))
    cond = st.selectbox("Condition", list(preset))
    sniffs = st.slider("Sniffs averaged", 1, 10, 1)
    cnt = st.slider("Observations", 10, 300, 100)
    cfg = replace(RANDOMIZED, n_sniffs=sniffs, **preset[cond])
    X, meta = simulate_recipe(R[name]["features"], R[name]["weights"], cnt, np.random.default_rng(11), cfg)
    out = n.predict(X, meta["humidity_measured"])
    acc = float(np.mean([o["forced_choice"] == name for o in out]))
    rej = float(np.mean([o["rejected"] for o in out]))
    a, b = st.columns(2)
    a.metric("Forced-choice accuracy", f"{acc:.1%}")
    b.metric("Abstention rate", f"{rej:.1%}")
    st.table(pd.Series([o["prediction"] for o in out]).value_counts().rename("count"))
    summ = D.read_json(C.NOSE_ARTIFACTS / "summary.json")
    res = D.read_json(C.NOSE_ARTIFACTS / "results.json")
    if summ and res:
        st.subheader("Recorded stress-test results (held-out simulated scenarios)")
        sel = summ["selected"]
        e = next(r for r in res if r["regime"] == "randomized" and r["classifier"] == sel["classifier"] and r["uses_humidity_reading"] == sel["uses_humidity_reading"])
        rows = [{"scenario": k, "accuracy": round(v["accuracy"], 3), "macro F1": round(v["macro_f1"], 3), "balanced acc.": round(v["balanced_accuracy"], 3)}
                for k, v in e["scenarios"].items() if "accuracy" in v]
        st.dataframe(pd.DataFrame(rows))
        cm = summ["selected_confusion_matrix_standard"]
        st.write("Confusion matrix, standard scenario (rows = true):")
        st.dataframe(pd.DataFrame(cm["matrix"], index=cm["labels"], columns=cm["labels"]))


# --------------------------------------------------------------------------------------------- Research dashboard
def research_dashboard() -> None:
    import matplotlib.pyplot as plt
    st.header("Research Dashboard")
    res = D.read_json(C.MOL_ARTIFACTS / "results.json")
    summ = D.read_json(C.MOL_ARTIFACTS / "summary.json")
    if not res or not summ:
        st.info("Run `python -m smell_lab.cli train-molecular` to generate benchmark artifacts.")
        return
    t1, t2, t3, t4, t5 = st.tabs(["Random vs scaffold", "Calibration", "Per-label", "Electronic nose", "Reproducibility"])
    with t1:
        fs = st.selectbox("Feature set", ["fp", "fp+core", "fp+ext"], index=2)
        rows = [{"split": r["split"], "model": r["model"], "ROC-AUC macro": r["test"]["roc_auc_macro"], "ROC-AUC micro": r["test"]["roc_auc_micro"],
                 "AP macro": r["test"]["ap_macro"], "AP micro": r["test"]["ap_micro"],
                 "AUC 95% CI": f"{r['test_ci95']['roc_auc_macro']['low']:.3f}-{r['test_ci95']['roc_auc_macro']['high']:.3f}"} for r in res if r["feature_set"] == fs]
        df = pd.DataFrame(rows)
        st.dataframe(df.round(4))
        piv = df.pivot(index="model", columns="split", values="ROC-AUC macro")
        st.bar_chart(piv)
        v1 = summ["v1_protocol_reference"]
        st.caption(f"v1-protocol reference (random 85/15, baseline model, built-in features): macro ROC-AUC {v1['test']['roc_auc_macro']:.4f}, micro {v1['test']['roc_auc_micro']:.4f}.")
    with t2:
        rel = D.read_json(C.MOL_ARTIFACTS / "reliability_selected.json")
        meta = D.read_json(C.SMELL_MODEL_DIR / "metadata.json")
        if rel and meta:
            fig, ax = plt.subplots(figsize=(5, 5))
            for key, lab in (("platt", "after Platt"), ("raw_output", "raw output")):
                ax.plot([b["mean_predicted"] for b in rel[key]], [b["observed_rate"] for b in rel[key]], "o-", label=lab)
            ax.plot([0, 1], [0, 1], "k--", lw=0.8)
            ax.set_xlabel("mean predicted"); ax.set_ylabel("observed rate"); ax.legend()
            st.pyplot(fig)
            c = meta["calibration"]["test_report"]
            st.write(f"Brier {c['brier_micro']:.4f} · skill vs prevalence {c['brier_skill_vs_prevalence']:.3f} · ECE {c['ece_uniform_10bins']:.4f}")
            st.caption(meta["calibration"]["caveat"])
    with t3:
        pl = D.read_json(C.MOL_ARTIFACTS / "per_label_selected_scaffold_test.json")
        if pl:
            st.dataframe(pd.DataFrame(pl).sort_values("support_pos", ascending=False))
    with t4:
        er = D.read_json(C.NOSE_ARTIFACTS / "results.json")
        if er:
            rows = []
            for e in er:
                row = {"regime": e["regime"], "classifier": e["classifier"] + ("+hum" if e["uses_humidity_reading"] else "")}
                row.update({k: round(v["accuracy"], 3) for k, v in e["scenarios"].items() if "accuracy" in v})
                rows.append(row)
            st.dataframe(pd.DataFrame(rows))
    with t5:
        st.json(D.read_json(C.MOL_ARTIFACTS / "manifest.json"))
        st.json(D.read_json(C.NOSE_ARTIFACTS / "manifest.json"))
        hist = read_history()
        st.write(f"Local run history: {len(hist)} entries")
        st.download_button("Download history (JSON)", json.dumps(hist, indent=2), "history.json")


# --------------------------------------------------------------------------------------------- Hardware lab
def hardware_lab() -> None:
    from smell_lab.hardware.protocol import HEATER_PROFILES_C
    from smell_lab.hardware.readiness import dataset_report, real_classification_enabled
    from smell_lab.hardware.recorder import SessionMeta, SimulatedDevice, record_session
    st.header("Hardware Lab - BME688 + ESP32")
    st.warning("Not validated on physical hardware. A BME688 heater sweep is NOT eight independent gas sensors "
               f"(it yields {len(HEATER_PROFILES_C)} time-multiplexed resistance readings at {list(HEATER_PROFILES_C)} °C).")
    try:
        import serial.tools.list_ports
        ports = [x.device for x in serial.tools.list_ports.comports()]
        st.write(f"pyserial installed. Ports detected: {ports or 'none'}")
    except ImportError:
        st.write("pyserial is not installed (optional): `pip install pyserial`.")
    rec_dir = Path("recordings")
    ok, reasons = real_classification_enabled(rec_dir)
    st.metric("Real-sensor classification", "ENABLED" if ok else "DISABLED")
    for r in reasons:
        st.write(f"- {r}")
    st.json(dataset_report(rec_dir))
    if st.button("Dry run with the simulated device (never counts as real data)"):
        with tempfile.TemporaryDirectory() as td:
            s = record_session(SimulatedDevice(20, seed=1, corrupt_every=9, fail_gas_every=13), SessionMeta("dryrun", "Test", mode="simulated_device"), Path(td), 20)
            st.json({k: s[k] for k in ("counters", "complete", "mode")})
    st.write("See docs/HARDWARE_GUIDE.md for wiring, firmware and the validation checklist.")


# --------------------------------------------------------------------------------------------- About
def about() -> None:
    st.header("About & Limitations")
    for f in ("LIMITATIONS.md",):
        path = C.PROJECT_ROOT / "docs" / f
        st.markdown(path.read_text() if path.exists() else "See docs/LIMITATIONS.md")
