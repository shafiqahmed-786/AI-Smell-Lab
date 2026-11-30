# Limitations

## Scientific
1. **Annotations, not measurements.** Labels are curated odor descriptors for 4983 molecules; they encode who described the smell and how, not thresholds, intensity or concentration effects. Perception differs between people.
2. **Generalisation to new chemistry is weaker than a random split suggests.** Deployed model: macro ROC-AUC 0.8564 (random) vs 0.8127 (scaffold); macro AP 0.3188 vs 0.2055. 26 of 138 descriptors have fewer than 50 positives and are weakly learned; per-label tables list support and undefined cases.
3. **Not OpenPOM's MPNN.** The model is a fingerprint baseline family. It does not reproduce the published MPNN benchmark, and the built-in fingerprint is not RDKit's Morgan fingerprint. RDKit-based features, Crippen logP and TPSA were **not evaluated** (RDKit could not be installed in the build environment).
4. **Scaffolds are Murcko-*style*.** Groups come from a Weisfeiler-Lehman hash of a graph-derived framework, not RDKit canonical scaffold SMILES; acyclic molecules are grouped by a functional signature. Near-analogues with different scaffolds can still straddle the split.
5. **Calibration is aggregate.** Platt scaling brings the aggregate ECE to 0.0063, but 56 rare descriptors share a pooled calibrator and are individually unverified; do not read a single descriptor's probability as exact.
6. **In-sample molecules.** Molecules that appear in the reference set were seen in training or evaluation; their predictions are not independent tests. The UI flags this.
7. **Data oddities kept, not hidden.** 140 multi-component structures, 110 structures with metals/inorganic atoms (including `[He]`), 3 duplicate molecular graphs (by WL hash).
8. **Mixtures** are a weighted average of single-molecule predictions; real olfactory mixtures are non-linear (masking, synergy). Weights are model inputs, not validated concentrations.
9. **Attribution is not chemistry.** Bit/atom attributions describe the model (or a linear surrogate with limited fidelity) and say nothing causal about odor.
10. **Similarity ≠ odor.** Tanimoto similarity and 2-D map proximity do not guarantee similar smell (Spearman between 2-D map distance and label overlap: -0.072).

## Electronic-nose simulation
1. Synthetic data with **assumed** parameter ranges; not a model of a BME688 or any validated sensor. Results are not real-world accuracy.
2. Performance depends strongly on training conditions: a model trained on narrow conditions collapses under realistic variation (0.906 → 0.456 for the v1-configuration Random Forest). Domain randomisation helps within the simulator but is still limited by what the simulator varies.
3. Abstention is weak: only 6.7% of novel mixtures and 33.2% of out-of-distribution compounds are rejected at a 5% false-rejection budget (false rejection on known samples: 5.1%). The unknown-class experiment is simulated, not experimentally validated.
4. Differences between the top classifiers are within sampling error; the "selected" classifier is a validation-set choice, not a proven winner.
5. v1's compound features used Crippen logP and Ertl TPSA (RDKit); v2 uses documented graph-derived proxies, so v1 and v2 simulators are different protocols.

## Hardware
Nothing in the hardware path has touched a real BME688/ESP32: firmware not compiled, parser/recorder tested only against a simulated device and fake serial ports. Official Bosch documentation could not be consulted offline; see open items in the hardware guide.

## Engineering
Streamlit UI executed only against a stub in the authoring sandbox; Ruff, mypy, Docker and GitHub Actions configs were written but not run there. See [VERIFICATION.md](VERIFICATION.md).
