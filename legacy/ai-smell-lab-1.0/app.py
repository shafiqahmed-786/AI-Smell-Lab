"""AI SMELL LAB — Teaching Machines to Smell. Streamlit UI (5 pages)."""
from __future__ import annotations

import json
import logging
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config
from config import MODEL_TYPE, SAMPLES_JSON

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

st.set_page_config(page_title="AI Smell Lab", page_icon="👃", layout="wide")
st.markdown(
    """<style>
    .stApp{background:#0e1626;color:#e8eef7}
    h1,h2,h3{color:#7dd3fc}
    .card{background:#16233a;border:1px solid #2a3f5f;border-radius:12px;padding:16px}
    </style>""",
    unsafe_allow_html=True,
)


@st.cache_resource
def _load_nose():
    import joblib

    from config import NOSE_METADATA, NOSE_MODEL

    if not NOSE_MODEL.exists():
        return None, {}
    return joblib.load(NOSE_MODEL), json.loads(NOSE_METADATA.read_text())


@st.cache_resource
def _load_smell():
    from smell_model import load_smell_model, model_info

    try:
        model, labels = load_smell_model()
        return model, labels, model_info()
    except Exception as exc:  # model not trained yet — show status, don't crash
        logger.warning("Smell model unavailable: %s", exc)
        return None, [], {"model_type": MODEL_TYPE, "error": str(exc)}


def load_samples() -> list[dict]:
    return json.loads(Path(SAMPLES_JSON).read_text())["samples"]


SAMPLES = load_samples()
nose_model, nose_meta = _load_nose()
smell_model, smell_labels, smell_info = _load_smell()

st.sidebar.title("👃 AI SMELL LAB")
page = st.sidebar.radio("Navigate", ["Home", "Sniff Lab", "Molecule Explorer", "Sensor Dashboard", "About / Research"])
st.sidebar.markdown("---")
st.sidebar.markdown(f"**Molecular model:** {MODEL_TYPE}")
st.sidebar.markdown(f"**Nose model:** {'Random Forest — trained' if nose_model is not None else 'Not trained yet — run `python train_nose.py`'}")
if nose_meta:
    st.sidebar.markdown(f"Nose accuracy (synthetic test): **{nose_meta.get('accuracy')}**")
st.sidebar.caption("⚠️ Simulated e-nose: virtual channels, not physical sensors. Synthetic accuracy ≠ real-world accuracy.")

if "history" not in st.session_state:
    st.session_state["history"] = []

if page == "Home":
    st.title("👃 AI SMELL LAB")
    st.subheader("Teaching Machines to Smell.")
    st.markdown(
        "Two AI engines, one lab: a molecular model that predicts what a molecule smells like "
        "from its structure, and a simulated 8-channel electronic nose that recognises six smells."
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Dataset molecules", "4,983")
    c2.metric("Odor descriptors", "138")
    c3.metric("Smell samples", "6")
    st.markdown("### Smell samples")
    cols = st.columns(3)
    for i, s in enumerate(SAMPLES):
        with cols[i % 3]:
            st.markdown(f"<div class='card'><h3>{s['emoji']} {s['name']}</h3><p>{s['description']}</p>"
                        f"<p>{len(s['molecules'])} aroma molecules</p></div>", unsafe_allow_html=True)
    st.info(f"Molecular model: {MODEL_TYPE}. It is NOT the original OpenPOM MPNN — see About / Research.")

elif page == "Sniff Lab":
    st.title("🔬 Interactive Sniff Lab")
    names = [s["name"] for s in SAMPLES]
    choice = st.selectbox("Select a smell sample", names)
    sample = next(s for s in SAMPLES if s["name"] == choice)
    st.markdown(f"## {sample['emoji']} {sample['name']}")
    st.write(sample["description"])
    st.markdown("### Aroma molecules")
    for m in sample["molecules"]:
        st.write(f"- **{m['name']}** — `{m['smiles']}` (weight {m['weight']}) — {m.get('source','')}")
    c_sniff, c_sniff5 = st.columns(2)
    sniff_one = c_sniff.button("👃 Sniff", type="primary")
    sniff_five = c_sniff5.button("👃 Sniff ×5 (averaged)")
    if sniff_one or sniff_five:
        from sensor import readings_to_vector, simulate_sniff, simulate_sniff_repeated
        from smell_model import predict_sample_smell

        repeated = None
        if sniff_five:
            repeated = simulate_sniff_repeated(sample["molecules"], n=5)
            reading = {k: v for k, v in repeated.items() if k != "sniffs"}
        else:
            reading = simulate_sniff(sample["molecules"])
        st.session_state["history"].append({"sample": sample["name"], **reading})
        st.markdown("### Section A — Electronic Nose")
        if repeated:
            st.write(f"Humidity: **{reading['humidity']}%** (mean of 5 sniffs, simulated 30–70%). "
                     "Averaging 5 sniffs cancels part of the per-sniff noise (σ=0.05) — "
                     "measured 335/360 correct vs 304/360 for a single sniff.")
        else:
            st.write(f"Humidity: **{reading['humidity']}%** (simulated, 30–70%). Each sniff adds Gaussian noise (σ=0.05), so readings vary slightly.")
        fig = px.bar(x=[f"Sensor {i+1}" for i in range(8)],
                     y=[reading[f"sensor_{i+1}"] for i in range(8)],
                     labels={"x": "Channel", "y": "Response (0–1)"}, title="Sensor responses")
        st.plotly_chart(fig, use_container_width=True)
        st.json(reading)
        st.markdown("### Section B — Nose Prediction")
        if nose_model is None:
            st.error("Nose classifier not trained. Run `python train_nose.py`.")
        else:
            vec = readings_to_vector(reading).reshape(1, -1)
            pred = nose_model.predict(vec)[0]
            proba = nose_model.predict_proba(vec)[0]
            classes = list(nose_model.classes_)
            st.success(f"Predicted smell: **{pred}** — model score {max(proba):.3f} (Random Forest vote share, not a calibrated probability)")
            if repeated is not None:
                indiv = [nose_model.predict(readings_to_vector(s).reshape(1, -1))[0]
                         for s in repeated["sniffs"]]
                agree = sum(1 for p in indiv if p == pred)
                st.write(f"Individual sniffs agreed **{agree}/5** with the averaged prediction "
                         f"({', '.join(indiv)}). Vanilla is the least reliable — even averaged "
                         "it was right only 42/60 in testing, vs 58–60/60 for the others.")
            fig2 = px.bar(x=classes, y=proba, labels={"x": "Smell", "y": "Vote share"}, title="Alternative categories")
            st.plotly_chart(fig2, use_container_width=True)
        st.markdown("### Section C — Molecular Smell Description")
        if smell_model is None:
            st.error("Molecular model not trained. Run `python train_smell_model.py`.")
        else:
            result = predict_sample_smell(sample["molecules"])
            top = result["top_descriptors"]
            fig3 = px.bar(x=[t["score"] for t in top], y=[t["descriptor"] for t in top], orientation="h",
                          labels={"x": "Score", "y": "Descriptor"}, title="Leading smell descriptors (weighted mixture)")
            st.plotly_chart(fig3, use_container_width=True)
            st.write("**Aggregated mixture:** " + ", ".join(f"{t['descriptor']} ({t['score']:.2f})" for t in top))
            for pm in result["per_molecule"]:
                st.write(f"- **{pm['name']}** ({pm['formula']}, {pm['molecular_weight']:.1f} Da): "
                         + ", ".join(f"{t['descriptor']} ({t['score']:.2f})" for t in pm["top_descriptors"]))
        st.markdown("### Section D — Explain the Results")
        st.write(
            "The nose prediction comes only from the 8 simulated sensor readings above (Random Forest over "
            "simulated channel responses). The molecular description comes independently from the fingerprint "
            "baseline applied to each ingredient SMILES, aggregated by the weights in samples.json. "
            "The two engines are separate: the sensor never identifies molecules, and the molecular model "
            "never sees sensor data. Leading descriptors are the highest weighted-mean scores; ingredient "
            "contributions are shown per molecule above."
        )

elif page == "Molecule Explorer":
    st.title("🧪 Molecule Explorer")
    smiles = st.text_input("Enter a SMILES string", value="COc1cc(C=O)ccc1O")
    if st.button("Predict smell"):
        from smell_model import calculate_molecular_features, predict_molecule_smell, validate_smiles

        valid, canonical = validate_smiles(smiles)
        if not valid:
            st.error(f"Invalid SMILES: {smiles!r}")
        else:
            st.success(f"Valid molecule — canonical SMILES: `{canonical}`")
            try:
                from rdkit import Chem
                from rdkit.Chem import Draw

                mol = Chem.MolFromSmiles(canonical)
                img = Draw.MolToImage(mol, size=(400, 300))
                st.image(img, caption="2D structure (RDKit)")
            except Exception as exc:
                st.warning(f"2D drawing unavailable ({exc}); structure data still shown below.")
            feats = calculate_molecular_features(canonical)
            st.json({k: v for k, v in feats.items() if k != "fingerprint_bits"})
            if smell_model is None:
                st.error("Molecular model not trained yet.")
            else:
                result = predict_molecule_smell(canonical)
                top = result["top_descriptors"]
                fig = px.bar(x=[t["score"] for t in top], y=[t["descriptor"] for t in top], orientation="h",
                             title="Top 5 descriptors")
                st.plotly_chart(fig, use_container_width=True)
                st.caption("Scores are model scores, NOT calibrated probabilities.")
                query = st.text_input("Search all 138 descriptors", "")
                rows = sorted(result["predictions"].items(), key=lambda kv: kv[1], reverse=True)
                if query:
                    rows = [r for r in rows if query.lower() in r[0].lower()]
                st.dataframe([{"descriptor": k, "score": round(v, 4)} for k, v in rows], use_container_width=True)

elif page == "Sensor Dashboard":
    st.title("📊 Sensor Dashboard")
    st.write(f"Classifier: Random Forest, simulator v{config.SIMULATOR_VERSION}. "
             "Metrics below are synthetic-test metrics only.")
    if nose_meta:
        c1, c2, c3 = st.columns(3)
        c1.metric("Accuracy (synthetic)", nose_meta.get("accuracy"))
        c2.metric("Macro F1", nose_meta.get("macro_f1"))
        c3.metric("Balanced accuracy", nose_meta.get("balanced_accuracy"))
        cm = nose_meta.get("confusion_matrix", [])
        labels = nose_meta.get("confusion_matrix_labels", [])
        if cm:
            fig = px.imshow(cm, x=labels, y=labels, text_auto=True, color_continuous_scale="Teal",
                            labels={"x": "Predicted", "y": "True"}, title="Confusion matrix (synthetic test)")
            st.plotly_chart(fig, use_container_width=True)
        st.json(nose_meta.get("per_class_report", {}))
    else:
        st.warning("No nose metadata — run `python train_nose.py`.")
    st.markdown("### Sniff history (this session)")
    if st.session_state["history"]:
        st.dataframe(st.session_state["history"], use_container_width=True)
    else:
        st.write("No sniffs yet in this session — use the Sniff Lab.")

else:  # About / Research
    st.title("📖 About / Research")
    st.markdown("""
**OpenPOM** — *A Principal Odor Map Unifies Diverse Tasks in Human Olfactory Perception*
(Lee et al., *Science* 2023, DOI 10.1126/science.ade4401; implementation by Barsainyan et al.,
github.com/BioMachineLearning/openpom). It maps molecules to 138 human odor descriptors.

**What this app actually uses:** the verified OpenPOM curated dataset
(`curated_GS_LF_merged_4983.csv`, 4,983 molecules, 138 labels), with a lightweight CPU baseline:
Morgan fingerprints (radius 2, 2048 bits) + descriptors, OneVsRest LogisticRegression.
It is **NOT** the original OpenPOM MPNN — that needs DeepChem/DGL/torch-CUDA and its published
checkpoint in this environment is only a 133-byte Git LFS pointer, not a real checkpoint.

**SMILES** is a text notation for a molecule's structure. **Multi-label classification** means one
molecule can carry several odor labels at once (e.g. vanillin: sweet, vanilla, creamy).

**Electronic nose:** 8 simulated virtual channels respond differently to molecular properties
(MolWt, LogP, TPSA, O/N/S counts, aromatic rings, volatility proxy), with Gaussian noise and
humidity variation. A Random Forest classifies the 8 readings into 6 smells. The classifier is
separate from the molecular model and is trained only on simulated data — synthetic accuracy
does **not** demonstrate real-world sensor accuracy.

**Limitations:** simulated sensors are not physical sensors; fingerprint baseline is weaker than
a graph neural network; scores are not calibrated probabilities; sample weights are illustrative.
Full details: `docs/LIMITATIONS.md`, `docs/MODEL_CARD.md`, `docs/DATASET.md`.

**Hardware (optional):** a Bosch BME688 + ESP32 extension is documented in `docs/HARDWARE_GUIDE.md`
and `hardware/bme688_esp32/`. Real Sensor Mode stays disabled until a device is verified.
""")
