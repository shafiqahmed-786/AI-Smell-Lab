# AI Smell Lab — Artificial Intelligence That Can Smell

**Teaching Machines to Smell.**

A locally runnable, CPU-only application that combines two independent ML systems:
a molecular smell predictor trained on the OpenPOM curated dataset, and a simulated
8-channel electronic nose (Random Forest) that recognises six smells.

## 1. Project overview

- **Molecular Smell Prediction Engine** — Morgan fingerprint + descriptor baseline
  (OneVsRest LogisticRegression) trained on 4,983 molecules with 138 odor labels.
- **Electronic Nose Classification Engine** — 8 simulated virtual sensor channels,
  Gaussian noise + humidity variation, Random Forest over 1,200 synthetic sniffs.
- **Integrated app** — Streamlit UI: pick a smell, press **Sniff**, see sensor
  responses, the nose prediction, and the molecular smell description.

## 2. Features

- 6 smell samples (Coffee, Vanilla, Mint, Lemon, Banana, Wood Smoke), each with
  validated aroma-molecule SMILES and illustrative weights.
- Molecule Explorer: any SMILES → validation, 2D structure (RDKit), properties,
  all 138 descriptor scores (searchable/sortable).
- Sensor Dashboard: sniff history, confusion matrix, per-class metrics.
- Reproducible seeds, saved model artifacts, full test suite.

## 3. System architecture

See `docs/ARCHITECTURE.md` (Mermaid diagrams).

## 4. How the molecular model works

RDKit parses SMILES → Morgan fingerprint (radius 2, 2048 bits) + 8 scaled
descriptors (MolWt, LogP, TPSA, heteroatoms, rotatable bonds, aromatic rings,
HBD, HBA) → OneVsRestClassifier(LogisticRegression, class_weight="balanced").
Output: a score for each of the 138 odor descriptors; top-5 ranked.
**This is an OpenPOM-dataset-based baseline, NOT the original OpenPOM MPNN.**
Scores are model scores, not calibrated probabilities.

## 5. How the electronic nose works

Each of 8 virtual channels weights molecular properties differently (MolWt,
LogP, TPSA, O/N/S counts, aromatic rings, volatility proxy). Mixture responses
are weight-aggregated, humidity (30–70%) nudges polar channels, Gaussian noise
(σ=0.05) is added, readings are clipped to [0,1]. A Random Forest (300 trees)
classifies the 8 readings into 6 smells. See `docs/LIMITATIONS.md` — these are
simulated channels, not physical sensors.

## 6. Dataset references and attribution

- Dataset: `curated_GS_LF_merged_4983.csv` (4,983 molecules, 138 labels),
  from the OpenPOM repository (github.com/BioMachineLearning/openpom),
  SHA256 `0c18b6e9f0f99b772203ba4da30a96b3d60db700349376cbafe23512a9baa704`.
- Paper: Lee et al., *A Principal Odor Map Unifies Diverse Tasks in Human
  Olfactory Perception*, Science 2023, DOI 10.1126/science.ade4401.
- OpenPOM implementation: Barsainyan et al. See `docs/DATASET.md`.

## 7. Installation

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-dev.txt   # for pytest
```
Or simply `./setup.sh` (Linux/macOS) / `setup.bat` (Windows). Python 3.10+,
CPU only, no GPU, no API keys. Tested on Python 3.12.3, Linux.

## 8. Model training

```bash
python scripts/download_data.py     # verifies 4,983 rows / 138 labels / SHA256
python scripts/validate_data.py
python scripts/preprocess_data.py   # writes data/processed/ + quality report
python train_nose.py                # 1,200 synthetic sniffs → models/nose_classifier.joblib
python train_smell_model.py         # baseline → models/smell_model/smell_baseline.joblib
```
Training is only needed once; the app loads saved artifacts and never retrains on open.

## 9. Application launch

```bash
streamlit run app.py        # or ./run.sh / run.bat
```

## 10. Testing

```bash
python test_app.py     # 36 checks, no browser needed
python -m pytest -q    # 10 tests
```

## 11. Hardware extension

Optional Bosch BME688 + ESP32: see `docs/HARDWARE_GUIDE.md` and
`hardware/bme688_esp32/`. Real Sensor Mode stays disabled until a device is
verified; a hardware classifier must be trained on real labelled recordings.

## 12. Limitations

- Simulated e-nose ≠ physical sensors; synthetic accuracy (0.808) ≠ real-world accuracy.
- Fingerprint baseline is weaker than the original OpenPOM MPNN; scores are not
  calibrated probabilities and saturate near 0/1.
- Sample weights are illustrative, not measured compositions.
- Full details: `docs/LIMITATIONS.md`, `docs/MODEL_CARD.md`.

## 13. Troubleshooting

- `Smell baseline not trained` → run `python train_smell_model.py`.
- `Nose classifier not trained` → run `python train_nose.py`.
- Invalid SMILES in Molecule Explorer → check the string; RDKit validation errors are shown.
- Streamlit port busy → `streamlit run app.py --server.port 8502`.
- RDKit Morgan deprecation warnings → resolved by using `GetMorganGenerator` (already in code).

## Measured results (this build, 17 Nov 2026)

| Model | Metric | Value |
|---|---|---|
| Molecular baseline (test n=748) | ROC-AUC macro | **0.8284** |
| | ROC-AUC micro | **0.8875** |
| | PR-AUC macro (every-other-label subsample) | 0.2939 |
| | Precision / recall macro @ score 0 | 0.2157 / 0.4347 |
| E-nose Random Forest (test n=240) | Accuracy | **0.8083** |
| | Macro F1 / balanced accuracy | 0.8089 / 0.8083 |

Tests: `python test_app.py` — **36 passed, 0 failed**; `pytest -q` — **10 passed**.
Streamlit smoke test: HTTP 200, no traceback.
