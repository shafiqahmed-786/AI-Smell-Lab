# Limitations

## Scientific
1. **Annotations, not measurements.** Labels are curated odor descriptors for {{n_rows}} molecules; they encode who described the smell and how, not thresholds, intensity or concentration effects. Perception differs between people.
2. **Generalisation to new chemistry is weaker than a random split suggests.** Deployed model: macro ROC-AUC {{sel_rand_auc_macro}} (random) vs {{sel_scaf_auc_macro}} (scaffold); macro AP {{sel_rand_ap_macro}} vs {{sel_scaf_ap_macro}}. {{labels_lt50}} of {{n_labels}} descriptors have fewer than 50 positives and are weakly learned; per-label tables list support and undefined cases.
3. **Not OpenPOM's MPNN.** The model is a fingerprint baseline family. It does not reproduce the published MPNN benchmark, and the built-in fingerprint is not RDKit's Morgan fingerprint. RDKit-based features, Crippen logP and TPSA were **not evaluated** (RDKit could not be installed in the build environment).
4. **Scaffolds are Murcko-*style*.** Groups come from a Weisfeiler-Lehman hash of a graph-derived framework, not RDKit canonical scaffold SMILES; acyclic molecules are grouped by a functional signature. Near-analogues with different scaffolds can still straddle the split.
5. **Calibration is aggregate.** Platt scaling brings the aggregate ECE to {{cal_ece}}, but {{cal_n_pooled}} rare descriptors share a pooled calibrator and are individually unverified; do not read a single descriptor's probability as exact.
6. **In-sample molecules.** Molecules that appear in the reference set were seen in training or evaluation; their predictions are not independent tests. The UI flags this.
7. **Data oddities kept, not hidden.** {{n_multi_component}} multi-component structures, {{n_inorganic}} structures with metals/inorganic atoms (including `[He]`), {{n_dup_hash}} duplicate molecular graphs (by WL hash).
8. **Mixtures** are a weighted average of single-molecule predictions; real olfactory mixtures are non-linear (masking, synergy). Weights are model inputs, not validated concentrations.
9. **Attribution is not chemistry.** Bit/atom attributions describe the model (or a linear surrogate with limited fidelity) and say nothing causal about odor.
10. **Similarity ≠ odor.** Tanimoto similarity and 2-D map proximity do not guarantee similar smell (Spearman between 2-D map distance and label overlap: {{odor_sp2d}}).

## Electronic-nose simulation
1. Synthetic data with **assumed** parameter ranges; not a model of a BME688 or any validated sensor. Results are not real-world accuracy.
2. Performance depends strongly on training conditions: a model trained on narrow conditions collapses under realistic variation ({{nose_narrow_rf_v1like_acc}} → {{nose_narrow_rf_std_acc}} for the v1-configuration Random Forest). Domain randomisation helps within the simulator but is still limited by what the simulator varies.
3. Abstention is weak: only {{nose_novel_reject}} of novel mixtures and {{nose_ood_reject}} of out-of-distribution compounds are rejected at a 5% false-rejection budget (false rejection on known samples: {{nose_frr}}). The unknown-class experiment is simulated, not experimentally validated.
4. Differences between the top classifiers are within sampling error; the "selected" classifier is a validation-set choice, not a proven winner.
5. v1's compound features used Crippen logP and Ertl TPSA (RDKit); v2 uses documented graph-derived proxies, so v1 and v2 simulators are different protocols.

## Hardware
Nothing in the hardware path has touched a real BME688/ESP32: firmware not compiled, parser/recorder tested only against a simulated device and fake serial ports. Official Bosch documentation could not be consulted offline; see open items in the hardware guide.

## Engineering
Streamlit UI executed only against a stub in the authoring sandbox; Ruff, mypy, Docker and GitHub Actions configs were written but not run there. See [VERIFICATION.md](VERIFICATION.md).
