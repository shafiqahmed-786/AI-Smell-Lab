# Portfolio pack (resume, interview prep, evidence)

_Every claim below is backed by a file in this repository; numbers are generated from `artifacts/`. Items not verified are labelled._

## A. Project title
**AI Smell Lab - Scaffold-Validated Molecular Odor Prediction & Domain-Randomised Electronic-Nose Simulation**

## B. Two-line summary
Offline ML system that ranks 138 odor descriptors for molecules (evaluated on scaffold-held-out chemistry with calibration and bootstrap CIs) and stress-tests a simulated 8-channel electronic nose with abstention, plus a hardware-ready BME688/ESP32 acquisition toolchain.
Built to be reproducible and defensible: pinned data, validation-only model selection, documented protocols, {{n_tests_passed}} automated tests.

## C. Resume bullets
1. **Built and rigorously evaluated** a multi-label odor-prediction pipeline on {{n_rows}} molecules × {{n_labels}} descriptors (Python, scikit-learn, NumPy/SciPy): custom SMILES graph parser, ECFP-style fingerprints, {{n_descriptors}} graph descriptors, Murcko-style scaffold splits; compared {{n_grid_configs}} model/feature/split configurations with bootstrap CIs - deployed Random Forest reaches macro ROC-AUC {{sel_scaf_auc_macro}} on held-out scaffolds (+{{improve_scaf_auc_macro}} over the v1 baseline family) and exposed a {{sel_gap_auc_macro}} random-vs-scaffold optimism gap.
2. **Engineered a domain-randomised electronic-nose simulator** (humidity, drift, noise, mixture ratio, device variation) with 8 held-out stress scenarios and novelty-aware abstention; showed that narrow-condition training drops from {{nose_narrow_rf_v1like_acc}} to {{nose_narrow_rf_std_acc}} accuracy under realistic variation while randomised training holds {{nose_rand_rf_std_acc}}, and that averaging 5 sniffs lifts the selected classifier from {{nose_sniff1}} to {{nose_sniff5}} (simulation only).
3. **Delivered reproducible, honest ML engineering:** SHA256-pinned dataset, resumable pipelines, run manifests, calibration evaluated on held-out scaffolds (aggregate ECE {{cal_ece}}, Brier skill {{cal_skill}} vs prevalence baseline, {{cal_n_pooled}} rare labels flagged), 11-section Streamlit app, CLI, and a CRC-checked BME688/ESP32 acquisition toolchain with fault-tolerant recorder and a readiness gate (hardware not yet validated); {{n_tests_passed}} automated tests plus self-audit that corrected 3 defects in the v1 documentation/metrics.

## D. Technology stack (genuinely used)
| Group | Items |
|---|---|
| Programming | Python 3.12, type hints, dataclasses, argparse CLI |
| Machine learning | scikit-learn (logistic regression, random forest, extra trees, SVM, HistGB, Ledoit-Wolf), multi-label evaluation, Platt calibration, bootstrap CIs, abstention/novelty detection |
| Computational chemistry | SMILES graph parsing, ECFP-style circular fingerprints, Murcko-style scaffolds, Tanimoto similarity (built-in implementation; RDKit only in the preserved v1 baseline) |
| Data engineering | NumPy, SciPy, pandas, feature caching keyed by dataset hash, JSON artifacts |
| Visualization | Streamlit (UI code - executed against a stub only in the build sandbox), matplotlib |
| Hardware | ESP32 / BME688 acquisition protocol design, Arduino firmware v2 (not compiled), pyserial integration (optional, untested on hardware) |
| MLOps | reproducibility manifests, resumable pipelines, Dockerfile / GitHub Actions / Ruff / mypy configuration (written; not executed in the build sandbox) |

## E. Interview preparation

### Two-minute explanation
I took a fingerprint-plus-logistic-regression odor model and asked whether its headline AUC was trustworthy. A random split put {{split_test_in_train_random}} of test molecules in a scaffold group that also appears in training, so I built a scaffold-grouped split (acyclic molecules grouped by functional signature) and re-evaluated. The honest gap is {{sel_gap_auc_macro}} macro ROC-AUC. I compared five model families across three feature sets, selected the deployment model on validation average precision only, calibrated outputs on validation data, and reported bootstrap intervals, per-label support and undefined labels. On the sensing side I turned a six-profile Gaussian-noise simulator into a domain-randomised one, built eight held-out stress scenarios and an abstention mechanism, and reported where it fails - abstention is weak. Finally I made the hardware path separate and gated, because four heater temperatures on one BME688 are not eight sensors.

### Architecture
See `docs/ARCHITECTURE.md`: chem → features → splits → grid → calibration → bundle; simulator → regimes/scenarios → abstention; hardware protocol → recorder → readiness gate; artifacts → Streamlit.

### Molecular feature engineering
Fingerprint bits capture local atom environments (radius 2, duplicates dropped); {{n_descriptors}} descriptors add size, heteroatom, ring, fsp3 and 17 functional-group indicators. Ablation (EVALUATION_REPORT §5) shows what each block buys; crucially, descriptors are scaled with train-only statistics. Logp/TPSA were not available in the built-in back-end - stated, not hidden.

### Multi-label classification
138 non-exclusive labels, median label has few positives → one-vs-rest logistic models and native multi-output forests; metrics per label with support, macro vs micro, AP over ROC for imbalance, top-k retrieval for the "which descriptors" use case; labels with no positives in a split are reported undefined.

### Scaffold split
Murcko-style framework per molecule; groups never straddle train/val/test; big groups to train, others shuffled; best of 300 seeded candidates chosen by label coverage (labels only). Acyclic molecules → functional-signature groups (singletons would reintroduce analogue leakage).

### Electronic nose and its limits
Simulator varies concentration, mixture ratio, humidity, device gain/baseline, drift, background and noise with **assumed** ranges. Control: narrow-regime training. Result: narrow training collapses under variation; randomisation recovers most of it; averaging sniffs helps; novelty-based abstention catches few unknowns. None of this is real-sensor accuracy.

### Evaluation methodology
Independent RNG streams for train/val/test scenarios; thresholds and calibrators from validation; deployment chosen on validation; test touched once per configuration; seed-stability over 4 seeds; bias-corrected bootstrap (plain percentile intervals were biased for AP - documented fix).

### Trade-offs to discuss
Built-in vs RDKit featurizer (hosting simplicity vs fidelity); data left out of the final model (evaluate-what-you-ship); trees' memory/size limits; pooled calibration for rare labels; surrogate explanations; simulator realism vs controllability.

### Likely questions
| Question | Evidence-based answer |
|---|---|
| Why not just report the random-split AUC? | It leaks analogues: {{split_test_in_train_random}} vs {{split_test_in_train_scaffold}} of test molecules share a scaffold group with train; gap {{sel_gap_auc_macro}} AUC / {{sel_gap_ap_macro}} AP (`docs/EVALUATION_REPORT.md` §2-4). |
| Did you beat the v1 baseline? | Yes under one protocol: +{{improve_scaf_auc_macro}} macro ROC-AUC on the same scaffold split, within a grid where differences smaller than CI width are not claimed. |
| Are the probabilities calibrated? | Aggregate yes under a pre-set rule (ECE {{cal_ece}}; the raw forest vote shares were {{cal_raw_ece}}, so Platt adds little in aggregate for this model - its value is a consistent per-label mapping). {{cal_n_pooled}} rare labels share a pooled calibrator and are flagged unverified. |
| Is this OpenPOM's model? | No - a fingerprint baseline family; no MPNN checkpoint was available offline. |
| How good is the e-nose? | Only simulated; {{nose_std_acc}} standard, {{nose_worst_acc}} on the hardest scenario; abstention rejects {{nose_novel_reject}} of novel mixtures. |
| What did testing catch? | Class-order bug in inference, pandas-3 NaN handling, biased CI, misleading calibration baseline, v1 doc errors (`docs/ENGINEERING_DECISIONS.md`). |
| What would you do with hardware? | Follow `docs/HARDWARE_GUIDE.md`: baseline, ≥3 sessions/class, ≥2 days, session-held-out evaluation before enabling classification. |

## F. Evidence matrix
| Claim | Source file | Artifact | Test | Report / demo |
|---|---|---|---|---|
| Scaffold-split macro ROC-AUC {{sel_scaf_auc_macro}}, macro AP {{sel_scaf_ap_macro}} | `smell_lab/molecular/train.py` | `artifacts/molecular/results.json`, `models/smell_model_v2/metadata.json` | `tests/test_metrics_splits_calibration.py`, `tests/test_molecular_inference.py` | EVALUATION_REPORT §1, §4a; `docs/img/random_vs_scaffold.png` |
| Random-vs-scaffold gap {{sel_gap_auc_macro}} | `smell_lab/molecular/splits.py` | `artifacts/molecular/splits.json` | `test_scaffold_split_is_group_disjoint_and_complete`, `test_random_split_leaks_groups...` | EVALUATION_REPORT §3 |
| Improvement over v1 baseline family +{{improve_scaf_auc_macro}} | `smell_lab/molecular/models.py` (`lr_balanced` = v1 config) | `results.json` | grid reproducible via CLI | EVALUATION_REPORT §1 |
| Calibration evaluated: aggregate ECE {{cal_ece}} (raw output {{cal_raw_ece}}), Brier skill {{cal_skill}} | `smell_lab/molecular/calibration.py` | `metadata.json`, `reliability_selected.json` | `test_platt_calibration_reduces_ece...` | EVALUATION_REPORT §8; `docs/img/reliability.png` |
| Bootstrap CIs | `smell_lab/molecular/metrics.py` | `results.json` (`test_ci95`) | `test_bootstrap_ci_brackets_point_estimate` | EVALUATION_REPORT §4 |
| Dataset audit (dups, salts, metals, imbalance) | `smell_lab/molecular/train.py::audit_dataset` | `artifacts/molecular/dataset_audit.json` | `test_dataset_checksum_matches_pinned_value` | `docs/DATASET.md` |
| E-nose domain randomisation helps | `smell_lab/enose/simulator.py`, `pipeline.py` | `artifacts/enose/results.json` | `tests/test_enose.py` | EVALUATION_REPORT §10; `docs/img/enose_scenarios.png` |
| Abstention evaluated (and weak) | `smell_lab/enose/uncertainty.py` | `artifacts/enose/results.json` | `test_abstention_thresholds_come_from_validation_quantiles` | EVALUATION_REPORT §10; `docs/img/enose_abstention.png` |
| Hardware protocol / recorder fault handling | `smell_lab/hardware/*.py`, `firmware_v2.ino` | - | `tests/test_hardware.py` | `docs/HARDWARE_GUIDE.md` (hardware **unvalidated**) |
| Reproducibility | `smell_lab/repro.py`, `smell_lab/cli.py verify` | `artifacts/*/manifest.json` | `test_bundle_checksum_matches_training_manifest` | `docs/EXPERIMENTS.md` |
| {{n_tests_passed}} tests pass | `tests/`, `test_app.py` | `artifacts/test_results.json` | - | `docs/VERIFICATION.md` |
