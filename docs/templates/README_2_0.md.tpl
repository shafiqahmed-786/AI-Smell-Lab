# 🧪 AI Smell Lab 2.0

**Molecular odor prediction + electronic-nose simulation, evaluated the way a skeptical reviewer would.**
CPU-only · offline inference · reproducible artifacts · every number below is generated from `artifacts/` by `scripts/make_reports.py`.

![Random vs scaffold split](docs/img/random_vs_scaffold.png)

AI Smell Lab predicts which of 138 odor descriptors a molecule is likely to carry (OpenPOM curated data, {{n_rows}} molecules), explains what drove the model, finds similar reference molecules, and lets you build mixtures. A second engine simulates an 8-channel electronic nose under realistic nuisance variation (humidity, drift, noise, mixture ratios), classifies the smell **or abstains**, and is stress-tested against held-out conditions. A BME688 + ESP32 acquisition toolchain is included but has **not** been validated on hardware.

> **Honesty box.** Molecular features here come from a built-in ECFP-style fingerprint, not RDKit Morgan and not the OpenPOM MPNN. The e-nose is a simulation with assumed parameters; its accuracy says nothing about physical sensors. The Streamlit UI could not be rendered in the authoring sandbox (see [docs/VERIFICATION.md](docs/VERIFICATION.md)).

*Screenshots: none are included. Streamlit could not be installed in the authoring sandbox, so the running app was never rendered there and no screenshot was faked; the charts in `docs/img/` are rendered from real experiment outputs. Run `streamlit run app.py` to see the UI.*

## Headline results (scaffold-split test, never used for tuning)

| Metric | Deployed model (`{{sel_model}}`, `{{sel_fs}}`) | v1 baseline family (same protocol) |
|---|---|---|
| Macro ROC-AUC | **{{sel_scaf_auc_macro}}** (95% CI {{sel_scaf_auc_macro_ci}}) | {{base_scaf_auc_macro}} |
| Macro average precision (all eligible labels) | **{{sel_scaf_ap_macro}}** (95% CI {{sel_scaf_ap_macro_ci}}) | {{base_scaf_ap_macro}} |
| Same model on a *random* split (leaky) | {{sel_rand_auc_macro}} / {{sel_rand_ap_macro}} | {{base_rand_auc_macro}} / {{base_rand_ap_macro}} |

* Random-vs-scaffold gap for the deployed model: **{{sel_gap_auc_macro}}** macro ROC-AUC, **{{sel_gap_ap_macro}}** macro AP - the random split overstates generalisation to new chemistry. On the random split {{split_test_in_train_random}} of test molecules share a scaffold group with training; on the scaffold split {{split_test_in_train_scaffold}}.
* v1 as published reported macro ROC-AUC {{v1_pub_auc_macro}} / micro {{v1_pub_auc_micro}} (RDKit features, random 85/15). Re-running that exact protocol with the built-in featurizer gives {{v1ref_auc_macro}} / {{v1ref_auc_micro}}. v1's macro "PR-AUC" {{v1_pub_ap_macro_subsampled}} was computed on every second label only and is not comparable with the all-label AP above. Protocols are kept apart in [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md).
* Calibration: Platt scaling fitted on validation data; held-out ECE {{cal_ece}} after Platt vs {{cal_raw_ece}} for the raw output, Brier {{cal_brier}} vs {{cal_raw_brier}} (Brier skill vs the prevalence baseline {{cal_skill}}). Advertised as calibrated probabilities: **{{cal_flag}}**; {{cal_n_pooled}} rare descriptors use a pooled calibrator and are marked † in the app.
* Retrieval: hit@1 {{topk_hit1}}, hit@5 {{topk_hit5}}, precision@5 {{topk_prec5}}.

**Electronic nose (simulated).** Trained only on narrow v1-like conditions, a Random Forest (v1 configuration) scores {{nose_narrow_rf_v1like_acc}} in those conditions but {{nose_narrow_rf_std_acc}} under realistic variation; trained with domain randomisation it scores {{nose_rand_rf_std_acc}} on the same variation. The selected classifier (`{{nose_sel}}`) reaches {{nose_std_acc}} (95% CI {{nose_std_ci}}) in the standard simulated scenario; the hardest scenario is `{{nose_worst_scenario}}` ({{nose_worst_acc}}). Averaging 5 sniffs lifts accuracy from {{nose_sniff1}} to {{nose_sniff5}}. Abstention is weak: at a 5% validation false-rejection budget it correctly rejects only {{nose_novel_reject}} of novel mixtures and {{nose_ood_reject}} of out-of-distribution compounds - published as-is.

For comparison, v1 reported e-nose accuracy {{v1_nose_acc}} on its narrow simulation; that number measures a different, easier protocol.

### Sample predictions (live from the shipped model)

{{sample_predictions}}

## Features
| Section | What it does |
|---|---|
| Sniff Lab | six preset recipes → simulated readings → e-nose verdict (or *Unknown*) + molecular profile |
| Molecule Explorer | SMILES → properties, 138-descriptor ranking, model attribution, nearest reference molecules |
| Batch Analyzer | CSV of SMILES → validation, ranking, downloadable CSV + summary |
| Mixture Lab | add/remove molecules, weights, normalise, odor prediction, simulated sensor response, ratio sweep |
| Molecular Similarity | Tanimoto search over the reference set (with the "similar structure ≠ similar smell" caveat) |
| Odor Map | PCA + clusters; shows that 2-D proximity barely tracks label overlap (Spearman {{odor_sp2d}}) |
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
Exact commands, counts and what could *not* be run in the authoring sandbox: [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Documentation
[Architecture](docs/ARCHITECTURE.md) · [Model cards](docs/MODEL_CARD.md) · [Dataset](docs/DATASET.md) · [Experiments](docs/EXPERIMENTS.md) · [Evaluation report](docs/EVALUATION_REPORT.md) · [Limitations](docs/LIMITATIONS.md) · [Hardware guide](docs/HARDWARE_GUIDE.md) · [Engineering decisions](docs/ENGINEERING_DECISIONS.md) · [Technical audit of v1](docs/TECHNICAL_AUDIT.md) · [Portfolio pack: resume bullets, interview prep, evidence matrix](docs/PORTFOLIO_PACK.md) · [Verification status](docs/VERIFICATION.md) · [Deployment](docs/DEPLOYMENT.md)

**Deliverables map:** technical audit → `docs/TECHNICAL_AUDIT.md`; before/after comparison, scaffold evaluation and e-nose stress tests → `docs/EVALUATION_REPORT.md` (§2, §3-4, §10); model cards → `docs/MODEL_CARD.md`; final test report → `docs/VERIFICATION.md` + `artifacts/test_results.json`; deployment → `docs/DEPLOYMENT.md`; resume description + evidence matrix → `docs/PORTFOLIO_PACK.md`.

## Hardware extension
BME688 + ESP32 acquisition (firmware v2, CRC-checked protocol, fault-tolerant recorder, labelled CSV sessions). **Not validated on physical hardware.** A heater sweep gives 4 time-multiplexed readings, not 8 independent channels, so it is kept separate from the simulator, and real-sensor classification stays disabled until a labelled dataset and session-held-out evaluation exist. See the [hardware guide](docs/HARDWARE_GUIDE.md).

## References (verify before citing)
* Lee et al., *A principal odor map unifies diverse tasks in olfactory perception*, Science 381 (2023); OpenPOM: github.com/BioMachineLearning/openpom
* Rogers & Hahn, *Extended-connectivity fingerprints*, J. Chem. Inf. Model. 50 (2010)
* Bemis & Murcko, *The properties of known drugs. 1. Molecular frameworks*, J. Med. Chem. 39 (1996)
* Platt (1999), *Probabilistic outputs for support vector machines*; Niculescu-Mizil & Caruana (2005), *Predicting good probabilities with supervised learning*

## Data & licence
Code: MIT (proposed - confirm before publishing). Data: OpenPOM / GoodScents / Leffingwell - **check upstream terms before redistributing**; see [docs/DATASET.md](docs/DATASET.md). v1 is preserved verbatim in `legacy/ai-smell-lab-1.0/`.
