# Technical audit of AI Smell Lab v1

_Scope: the uploaded archive `ai-smell-lab-complete.zip`, inspected in full. v1 is preserved verbatim in `legacy/ai-smell-lab-1.0/`._

## 1. Immutable baseline
- {{v1_n_files}} files checksummed (SHA256) before any change: `legacy/BASELINE_CHECKSUMS.sha256`. No git history was in the archive, so file checksums are the baseline record.
- Dataset `data/raw/curated_GS_LF_merged_4983.csv`: `{{dataset_sha}}` (matches the value pinned in v1 metadata).
- v1 models: `nose_classifier.joblib` `{{v1_nose_sha}}`; `smell_baseline.joblib` `{{v1_smell_sha}}`.

## 2. What could and could not be executed in the audit environment
| Step requested | Result |
|---|---|
| Run existing tests (`python test_app.py`, `pytest -q`) | **Could not run**: `ModuleNotFoundError: rdkit` (RDKit, Streamlit and pytest are not installed and there is no network). `test_app.py` fails at its first SMILES check. v1's "36 passed / 10 passed" claims are therefore **unverified here**. |
| Load both trained models | **Done.** Under scikit-learn 1.9.1 the e-nose Random Forest (300 trees, 8 features, 6 classes) loads and predicts; the molecular OneVsRest logistic model loads (138 estimators, 2056 coefficients each, `decision_function` returns 138 scores). |
| Inference on the six samples | **Could not run** (needs RDKit featurisation). |
| Baseline evaluation report | Published metrics recorded from v1 metadata (below); **not independently reproduced** with RDKit features. A like-for-like re-run of the v1 split/model with the built-in featurizer is in EVALUATION_REPORT §2. |

## 3. v1 claims vs verification
| v1 statement | Finding |
|---|---|
| 4,983 molecules × 138 binary labels; no exact duplicates | **Verified** from the CSV (checksum matches). |
| Macro ROC-AUC {{v1_pub_auc_macro}}, micro {{v1_pub_auc_micro}} (random 85/15, n_test={{v1_pub_n_test}}) | Recorded in metadata; not re-run with RDKit. |
| "PR-AUC macro 0.2939" | Computed on **every second** eligible label (`present[::2]` in `train_smell_model.py`); a subsample, not a macro over all labels. Not comparable with all-label AP. |
| `DATASET.md`: label counts "from 32 (bergamot) to 388 (oily)" | **Wrong.** Data: {{label_min}} to {{label_max}}. v1's own `data_quality_report.json` is correct. |
| README: "`pytest -q` — 10 passed" | The test files contain {{v1_pytest_functions}} test functions; claim looks stale (unverified here). |
| Split "by deduplicated canonical SMILES - no leakage" | Rows are shuffled at random (`train_test_split`); structural analogues and shared scaffolds are not controlled (random split: {{split_test_in_train_random}} of test molecules share a scaffold group with train). |
| Sigmoid of decision score shown as probability | Uncalibrated (class-weight-balanced logistic regression inflates scores). 2.0 calibrates on validation data and checks it. |
| E-nose accuracy {{v1_nose_acc}} / macro-F1 {{v1_nose_f1}} | Synthetic, narrow conditions (one fixed mixture per class, Gaussian noise σ=0.05, humidity 30-70 %RH). Not comparable with 2.0's stress scenarios. |
| "single sniff ~84%, 5 sniffs ~93%" (v1 limitations doc) | Not reproducible here (RDKit); 2.0 re-measures sniff averaging in its own simulator. |

## 4. Defects and risks found in v1
1. **Silent invalid gas readings:** `sensor_hardware.py` computes `log10(max(gas, 1.0))`; the firmware writes `-1` for a failed read, which becomes a plausible-looking feature value 0. 2.0 parses `-1` as invalid and refuses to featurise it.
2. **No integrity check or sequence numbers** on the serial protocol; garbled lines and dropped readings are undetectable. 2.0 adds CRC8, sequence numbers, status bits and fault counters.
3. **Hardware/simulator conflation:** four heater temperatures from one BME688 were treated as a feature vector alongside an 8-channel simulator. 2.0 keeps them apart and gates real-sensor classification.
4. **Absolute path leak:** `data_quality_report.json` contains `/home/hatch/workspace/...`.
5. **No scaffold evaluation, no CIs, no per-label support**, headline metric on a single seed.
6. **Documentation drift:** the same quantities appear in README, model card, metadata and dataset notes with differing values (examples above). 2.0 renders every number from artifacts and tests the docs against them.
7. **Heavy dependence on RDKit for all demo paths** (including the e-nose simulator inputs), which makes the app impossible to run where RDKit is unavailable. 2.0 ships a built-in back-end.

## 5. What 2.0 preserved
All v1 code, data, models and docs in `legacy/`; the v1 model configuration is the `lr_balanced` entry of the 2.0 grid; the six sample recipes (`samples.json`) are unchanged; CPU-only inference is retained.
