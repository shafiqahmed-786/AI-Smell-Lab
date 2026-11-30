# 🧪 AI Smell Lab 2.0

**Molecular odor prediction + electronic-nose simulation, evaluated the way a skeptical reviewer would.**
CPU-only · offline inference · reproducible artifacts · every number below is generated from `artifacts/` by `scripts/make_reports.py`.

![Random vs scaffold split](img/random_vs_scaffold.png)

AI Smell Lab predicts which of 138 odor descriptors a molecule is likely to carry (OpenPOM curated data, 4983 molecules), explains what drove the model, finds similar reference molecules, and lets you build mixtures. A second engine simulates an 8-channel electronic nose under realistic nuisance variation (humidity, drift, noise, mixture ratios), classifies the smell **or abstains**, and is stress-tested against held-out conditions. A BME688 + ESP32 acquisition toolchain is included but has **not** been validated on hardware.

> **Honesty box.** Molecular features here come from a built-in ECFP-style fingerprint, not RDKit Morgan and not the OpenPOM MPNN. The e-nose is a simulation with assumed parameters; its accuracy says nothing about physical sensors. The Streamlit UI could not be rendered in the authoring sandbox (see [docs/VERIFICATION.md](VERIFICATION.md)).

*Screenshots: none are included. Streamlit could not be installed in the authoring sandbox, so the running app was never rendered there and no screenshot was faked; the charts in `docs/img/` are rendered from real experiment outputs. Run `streamlit run app.py` to see the UI.*

## Headline results (scaffold-split test, never used for tuning)

| Metric | Deployed model (`random_forest`, `fp+ext`) | v1 baseline family (same protocol) |
|---|---|---|
| Macro ROC-AUC | **0.8127** (95% CI 0.796-0.830) | 0.7738 |
| Macro average precision (all eligible labels) | **0.2055** (95% CI 0.185-0.226) | 0.1806 |
| Same model on a *random* split (leaky) | 0.8564 / 0.3188 | 0.8169 / 0.2867 |

* Random-vs-scaffold gap for the deployed model: **0.044** macro ROC-AUC, **0.113** macro AP - the random split overstates generalisation to new chemistry. On the random split 90.2% of test molecules share a scaffold group with training; on the scaffold split 0.0%.
* v1 as published reported macro ROC-AUC 0.8284 / micro 0.8875 (RDKit features, random 85/15). Re-running that exact protocol with the built-in featurizer gives 0.8312 / 0.8875. v1's macro "PR-AUC" 0.2939 was computed on every second label only and is not comparable with the all-label AP above. Protocols are kept apart in [docs/EVALUATION_REPORT.md](EVALUATION_REPORT.md).
* Calibration: Platt scaling fitted on validation data; held-out ECE 0.0063 after Platt vs 0.0063 for the raw output, Brier 0.0266 vs 0.0268 (Brier skill vs the prevalence baseline 0.137). Advertised as calibrated probabilities: **yes (aggregate)**; 56 rare descriptors use a pooled calibrator and are marked † in the app.
* Retrieval: hit@1 0.552, hit@5 0.871, precision@5 0.359.

**Electronic nose (simulated).** Trained only on narrow v1-like conditions, a Random Forest (v1 configuration) scores 0.906 in those conditions but 0.456 under realistic variation; trained with domain randomisation it scores 0.700 on the same variation. The selected classifier (`svm_rbf`) reaches 0.714 (95% CI 0.683-0.742) in the standard simulated scenario; the hardest scenario is `increased_noise` (0.452). Averaging 5 sniffs lifts accuracy from 0.710 to 0.828. Abstention is weak: at a 5% validation false-rejection budget it correctly rejects only 6.7% of novel mixtures and 33.2% of out-of-distribution compounds - published as-is.

For comparison, v1 reported e-nose accuracy 0.8083 on its narrow simulation; that number measures a different, easier protocol.

### Sample predictions (live from the shipped model)

| Molecule | SMILES | Top descriptors (calibrated probability) | In reference set? |
|---|---|---|---|
| Vanillin | `COc1cc(C=O)ccc1O` | vanilla (0.98), sweet (0.89), spicy (0.82), phenolic (0.33) | yes (in-sample) |
| Limonene | `CC1=CCC(CC1)C(C)=C` | herbal (0.87), pine (0.78), spicy (0.65), citrus (0.58) | yes (in-sample) |
| Isoamyl acetate | `CC(C)CCOC(C)=O` | fruity (0.96), apple (0.62), banana (0.53), winey (0.44) | yes (in-sample) |
| Furfuryl mercaptan | `SCc1ccco1` | meaty (0.97), sulfurous (0.96), roasted (0.35), coffee (0.35) | yes (in-sample) |
| Menthol | `CC(C)C1CCC(C)CC1O` | herbal (0.61), mint (0.53), camphoreous (0.47), woody (0.36) | yes (in-sample) |
| 4-Ethylphenyl acetate | `CCc1ccc(OC(C)=O)cc1` | floral (0.76), sweet (0.64), fruity (0.61), herbal (0.21) | no |

## Features
| Section | What it does |
|---|---|
| Sniff Lab | six preset recipes → simulated readings → e-nose verdict (or *Unknown*) + molecular profile |
| Molecule Explorer | SMILES → properties, 138-descriptor ranking, model attribution, nearest reference molecules |
| Batch Analyzer | CSV of SMILES → validation, ranking, downloadable CSV + summary |
| Mixture Lab | add/remove molecules, weights, normalise, odor prediction, simulated sensor response, ratio sweep |
| Molecular Similarity | Tanimoto search over the reference set (with the "similar structure ≠ similar smell" caveat) |
| Odor Map | PCA + clusters; shows that 2-D proximity barely tracks label overlap (Spearman -0.072) |
| Electronic Nose | simulated stress scenarios and recorded benchmark results |
| Research Dashboard | benchmarks, calibration, per-label table, e-nose scenarios, manifests |
| Hardware Lab | BME688 status, dry-run acquisition, readiness gate for real-sensor classification |

## Quick start

**Linux / macOS**
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m smell_lab.cli verify      # checks dataset + model checksums, works offline
streamlit run app.py
```
**Windows (PowerShell)**
```powershell
py -3 -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m smell_lab.cli verify
streamlit run app.py
```
**Docker** (CPU only; Dockerfile not built in the authoring sandbox): `docker build -t ai-smell-lab . && docker run -p 8501:8501 ai-smell-lab`

### CLI
```bash
python -m smell_lab.cli predict "COc1cc(C=O)ccc1O"
python -m smell_lab.cli similar "CC(C)CCOC(C)=O" -k 5
python -m smell_lab.cli batch molecules.csv out.csv
python -m smell_lab.cli train-molecular && python -m smell_lab.cli train-enose   # retrain (~15 min, 1 CPU)
python -m smell_lab.cli record --simulate --sample-id demo --label Coffee         # hardware dry run
python scripts/make_reports.py                                                   # regenerate docs from artifacts
```

## Demonstration workflow
1. **Sniff Lab** → choose *Coffee* → *Run sniff*. 2. Read the simulated 8-channel bars and the e-nose verdict. 3. Open *Per-molecule predictions* for the molecular profile. 4. **Molecule Explorer** → paste any SMILES. 5. **Mixture Lab** → add a second molecule, change weights, watch the profile and the simulated readings move.

## Testing
```bash
python test_app.py      # dependency-light end-to-end smoke checks
pytest -q               # full suite
ruff check . && mypy    # lint + types (configured in pyproject.toml)
```
Exact commands, counts and what could *not* be run in the authoring sandbox: [docs/VERIFICATION.md](VERIFICATION.md).

## Documentation
[Architecture](ARCHITECTURE.md) · [Model cards](MODEL_CARD.md) · [Dataset](DATASET.md) · [Experiments](EXPERIMENTS.md) · [Evaluation report](EVALUATION_REPORT.md) · [Limitations](LIMITATIONS.md) · [Hardware guide](HARDWARE_GUIDE.md) · [Engineering decisions](ENGINEERING_DECISIONS.md) · [Technical audit of v1](TECHNICAL_AUDIT.md) · [Portfolio pack: resume bullets, interview prep, evidence matrix](PORTFOLIO_PACK.md) · [Verification status](VERIFICATION.md) · [Deployment](DEPLOYMENT.md)

**Deliverables map:** technical audit → `docs/TECHNICAL_AUDIT.md`; before/after comparison, scaffold evaluation and e-nose stress tests → `docs/EVALUATION_REPORT.md` (§2, §3-4, §10); model cards → `docs/MODEL_CARD.md`; final test report → `docs/VERIFICATION.md` + `artifacts/test_results.json`; deployment → `docs/DEPLOYMENT.md`; resume description + evidence matrix → `docs/PORTFOLIO_PACK.md`.

## Hardware extension
BME688 + ESP32 acquisition (firmware v2, CRC-checked protocol, fault-tolerant recorder, labelled CSV sessions). **Not validated on physical hardware.** A heater sweep gives 4 time-multiplexed readings, not 8 independent channels, so it is kept separate from the simulator, and real-sensor classification stays disabled until a labelled dataset and session-held-out evaluation exist. See the [hardware guide](HARDWARE_GUIDE.md).

## References (verify before citing)
* Lee et al., *A principal odor map unifies diverse tasks in olfactory perception*, Science 381 (2023); OpenPOM: github.com/BioMachineLearning/openpom
* Rogers & Hahn, *Extended-connectivity fingerprints*, J. Chem. Inf. Model. 50 (2010)
* Bemis & Murcko, *The properties of known drugs. 1. Molecular frameworks*, J. Med. Chem. 39 (1996)
* Platt (1999), *Probabilistic outputs for support vector machines*; Niculescu-Mizil & Caruana (2005), *Predicting good probabilities with supervised learning*

## Data & licence
Code: MIT (proposed - confirm before publishing). Data: OpenPOM / GoodScents / Leffingwell - **check upstream terms before redistributing**; see [docs/DATASET.md](DATASET.md). v1 is preserved verbatim in `legacy/ai-smell-lab-1.0/`.
