# Engineering decisions

| # | Decision | Why | Trade-off |
|---|---|---|---|
| 1 | Keep Streamlit | one-file local app, no JS build, CPU-friendly | limited layout control; UI verified only against a stub in the sandbox |
| 2 | Two chemistry back-ends behind a featurizer contract; ship the pure-Python one | RDKit could not be installed in the build sandbox, and a dependency-free path makes the deployed app easy to host | built-in fingerprint is not RDKit-compatible; RDKit features/logP/TPSA unevaluated |
| 3 | Never compare protocols silently | v1 numbers (RDKit, random 85/15, AP on every 2nd label) are a different protocol from 2.0 | more tables, fewer one-line claims |
| 4 | Scaffold split with label-coverage-based candidate selection (labels only) | a random split put {{split_test_in_train_random}} of test molecules in a scaffold group seen in training | with rare labels some test labels are undefined; reported explicitly |
| 5 | Acyclic molecules grouped by functional signature | pooling them in one group or leaving singletons both weaken the split | coarse signature may over-group |
| 6 | Select the deployed model on **validation** macro AP; evaluate what you ship | prevents test-set tuning; metrics describe the artifact | final model never sees val/test rows (less data) |
| 7 | Platt (not isotonic) with pooled fallback for rare labels | isotonic overfits tiny positive counts | rare-label calibration is approximate and flagged † |
| 8 | Trees with `min_samples_leaf=3`, 100 trees | multi-output trees with 138 outputs exhausted 3 GB RAM when fully grown; bundle stays {{bundle_mb}} MB | slightly weaker than unconstrained forests (not tuned) |
| 9 | Explanations from a linear surrogate when the model is non-linear, with fidelity reported | per-prediction attributions need a linear model | surrogate ≠ deployed model |
| 10 | Half-sample (delete-d jackknife) intervals instead of the bootstrap | the ordinary bootstrap duplicates molecules and inflated average precision: percentile intervals missed their point estimate in 14 of 120 cases in the first run, and a bias-corrected variant collapsed to a zero-width interval for the deployed model's macro AP | normal-approximation intervals; molecule-level resampling still ignores scaffold clustering |
| 11 | Domain-randomised e-nose training, narrow regime kept as a control | tests whether randomisation actually helps | simulator assumptions bound the conclusion |
| 12 | Abstention thresholds from validation in-distribution quantiles | no test leakage, simple to audit | weak detection of novel inputs (reported) |
| 13 | Separate hardware representation + readiness gate | a heater sweep is 4 multiplexed readings, not 8 sensors | real-sensor classifier blocked until data exist |
| 14 | v2 serial protocol with CRC8, sequence numbers and status bits; parser rejects `-1` sentinels | v1 turned a failed read (-1) into log10(1)=0, a plausible-looking feature | firmware not compiled/tested on hardware |
| 15 | No LangChain/LLM/agents/paid APIs | nothing in the problem needs them | - |
| 16 | Resumable training grid (per-config cache) | the build sandbox restarts killed long jobs | cache must be cleared when the grid changes |
| 17 | Numbers in docs are rendered from artifacts; a test re-renders and diffs | prevents drift between README, model card, report | docs templates must use placeholders |

## Bugs found by testing the build itself
- e-nose inference mapped probabilities to class names in recipe order instead of the estimator's sorted order (caught by an accuracy test; fixed).
- pandas 3 `astype(str)` keeps NaN, which crashed blank-SMILES handling in batch analysis (caught by test; fixed).
- Misleading "raw sigmoid" calibration reference for tree models in the first bundle metadata (fixed: reference is the raw vote share).
