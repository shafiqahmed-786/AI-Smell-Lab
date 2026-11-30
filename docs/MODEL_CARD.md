# Model cards

_Generated from `models/*/metadata.json`; numbers match `docs/EVALUATION_REPORT.md`._

## Molecular odor model (`models/smell_model_v2`)

| | |
|---|---|
| Version | 2.0.0 |
| Task | multi-label odor-descriptor ranking for a single molecule (138 OpenPOM descriptors) |
| Featurizer | `builtin-ecfp4-2048@1.0.0` - ECFP-style circular fingerprint (radius 2, 2048 bits, **not** RDKit-compatible) + `fp+ext` descriptors |
| Estimator | `random_forest` {"n_estimators": 100, "min_samples_leaf": 3, "max_features": "sqrt", "random_state": 42} |
| Training data | OpenPOM curated set, 4983 molecules; scaffold-split train partition only (3488 train / 748 val / 747 test) |
| Selection | highest validation macro average precision over a fixed grid (5 models × 3 feature sets) |
| Scaffold-test macro ROC-AUC | 0.8127 (95% CI 0.796-0.830) |
| Scaffold-test macro AP | 0.2055 (95% CI 0.185-0.226) |
| Calibration | Platt per label, pooled for 56 rare labels; aggregate ECE 0.0063, Brier 0.0266; outputs advertised as calibrated probabilities: yes (aggregate) |
| Bundle SHA256 | `64ec466462bc65be78cf3af6682816c7767997392b165eb156ff0217341aaed2` |
| Seed | 42 |

**Intended use:** exploring structure-odor associations, ranking candidate descriptors, teaching/portfolio demonstration.
**Not for:** regulatory, safety, allergen or fragrance-formulation decisions; as a substitute for a sensory panel.

**Known limits**
- Trained on crowd-curated odor *annotations* (a few experts/sources per molecule), not measured thresholds or intensities.
- Generalisation to new scaffolds is clearly lower than on a random split (see evaluation report); rare descriptors are weak.
- Predictions for molecules that are in the reference set are in-sample.
- 140 multi-component structures and 110 structures with metals/inorganic atoms are in the data and kept; the model is not meaningful for them.
- Mixture predictions are an unvalidated weighted average of single-molecule predictions.
- This is a fingerprint baseline; it is **not** the OpenPOM message-passing network and makes no claim to reproduce its benchmark.
- Attribution (see `smell_lab/molecular/explain.py`) describes the model, not chemistry; when the deployed model is non-linear it comes from a linear surrogate of limited fidelity.

## Electronic-nose classifier (`models/nose_v2`) - SIMULATION ONLY

| | |
|---|---|
| Version | 2.0.0 (simulator 2.0.0) |
| Task | classify an 8-channel *simulated* reading into 6 smell recipes, or abstain |
| Classifier | `svm_rbf`, trained on the domain-randomised regime |
| Validation macro-F1 | 0.718 |
| Standard simulated scenario accuracy | 0.714 (95% CI 0.683-0.742) |
| Worst tested scenario | increased_noise: 0.452 |
| Abstention | reject if confidence < τ or novelty > τ; 5% validation false-rejection budget |
| Bundle SHA256 | `c5d903188a52ec35bf0e4f285057bb272735c3c4da666afbff509676a8a6000e` |

**What it is not:** a model of a BME688 or any physical sensor. All nuisance parameters (humidity, drift, noise, gain) are assumed values. Accuracy here says nothing about real-world accuracy. Real-sensor classification is disabled until a labelled hardware dataset and a session-held-out evaluation exist (`smell_lab/hardware/readiness.py`).
