# Experiments

_Protocol facts are read from `artifacts/*/manifest.json`; results live in `docs/EVALUATION_REPORT.md`._

## Molecular
- **Fixed before any test metric was inspected:** feature sets `fp`, `fp+core`, `fp+ext`; models `lr_balanced` (the v1 configuration), `lr_unweighted`, `extra_trees`, `random_forest`, `tanimoto_knn`; random and scaffold 70/15/15 splits.
- **Leakage controls:** descriptor scaler fitted on train only; global threshold and Platt calibrators fitted on validation only; test touched once per configuration; deployed configuration chosen by *validation* macro AP on the scaffold split; scaffold-split candidates ranked by label coverage (labels only).
- **Seeds:** main 42; stability [43, 44, 45].
- **Intervals:** 95% half-sample (delete-d jackknife, d=n/2) normal interval around the point estimate; molecule-level, ignores scaffold clustering, B=200 half-samples.
- **Library versions:** {"numpy": "2.5.4", "scipy": "1.18.1", "pandas": "3.0.6", "scikit-learn": "1.9.1", "joblib": "1.6.0", "matplotlib": "3.11.2"}, Python 3.12.3.
- **Not run:** original OpenPOM MPNN (no verified checkpoint available offline), RDKit features (RDKit not installable in the build sandbox), UMAP (not a dependency), gradient-boosted trees (cost).

## Electronic nose (simulated)
- **Simulator v2.0.0** nuisance parameters (all assumed): `{"humidity_range": [20.0, 80.0], "conc_range": [0.6, 1.6], "ratio_sigma": 0.3, "noise_sigma_range": [0.03, 0.08], "gain_sigma": 0.05, "baseline_sigma": 0.02, "background_sigma": 0.03, "drift_scale": 0.02, "drift_time_range": [0.0, 0.5], "n_sniffs": 1, "humidity_meas_sigma": 1.5}`; narrow (v1-like) regime: `{"humidity_range": [30.0, 70.0], "conc_range": [1.0, 1.0], "ratio_sigma": 0.0, "noise_sigma_range": [0.05, 0.05], "gain_sigma": 0.0, "baseline_sigma": 0.0, "background_sigma": 0.0, "drift_scale": 0.0, "drift_time_range": [0.0, 0.0], "n_sniffs": 1, "humidity_meas_sigma": 1.5}`.
- **Seeds / streams:** {'train_randomized': 1001, 'train_narrow': 1002, 'val': 2001, 'scenario_base': 3000, 'model': 42}; every test scenario draws its own stream.
- **Sizes per class:** {'train_per_class': 600, 'val_per_class': 200, 'test_per_class': 150}.
- **Regimes:** *narrow* (nominal conditions, emulating v1 training) vs *randomized* (domain randomisation over concentration, mixture ratio, humidity, noise, device gain/baseline, drift, background).
- **Selection:** highest validation macro-F1 (randomized regime, standard conditions).
