# Model Card

## Molecular smell model (smell_model.py / train_smell_model.py)

- **Model type:** OpenPOM-dataset-based baseline — Morgan fingerprint (radius 2,
  2048 bits) + 8 molecular descriptors, OneVsRestClassifier(LogisticRegression,
  class_weight="balanced", solver="liblinear", C=1.0, max_iter=1000).
  **NOT the original OpenPOM MPNN.**
- **Data source:** OpenPOM curated dataset `curated_GS_LF_merged_4983.csv`
  (4,983 molecules, 138 binary odor labels). See `docs/DATASET.md`.
- **Labels:** 138 descriptors (alcoholic … woody), in dataset column order,
  saved in `models/smell_model/labels.json`.
- **Training:** 4,235 train / 748 test (85/15, seed 42, deduplicated canonical
  SMILES). Featurisation ~5 s, training 19.7 s on 4 CPUs.
- **Evaluation (held-out test, n=748):** ROC-AUC macro **0.8284**, micro
  **0.8875**; PR-AUC macro (every-other-label subsample) 0.2939; precision
  macro 0.2157 / recall macro 0.4347 at decision score 0. The 0.83 ROC-AUC in
  the OpenPOM paper is for the original MPNN under a different methodology —
  the near-coincidence of 0.8284 must not be presented as reproducing it.
- **Intended uses:** educational exploration of molecule→odor relationships;
  ranking descriptors for a molecule or a sample's ingredients.
- **Limitations:** fingerprint baseline is weaker than a GNN; rare labels have
  few positives (some <50) so per-label scores are noisy; raw scores are
  sigmoid(decision function) — compressed near 0/1, NOT calibrated probabilities;
  training labels are curated human annotations, not ground-truth physics.
- **Known biases:** dataset is a curated GoodScents/Leffingwell merge — skewed
  toward perfumery/flavour chemistry; under-represents e.g. malodour chemistry.

## Electronic nose classifier (train_nose.py)

- **Model type:** RandomForestClassifier (300 trees, seed 42).
- **Data source:** 1,200 synthetic sniffs (200 per class × 6 samples) from the
  simulated 8-channel sensor (`sensor.py`, v1.0.0), split 960 train / 240 test.
- **Evaluation (synthetic test, n=240):** accuracy **0.8083**, macro F1
  **0.8089**, balanced accuracy 0.8083. Confusion matrix (rows=true,
  cols=predicted, order Coffee/Vanilla/Mint/Lemon/Banana/Wood Smoke):
  `[[31,7,0,0,0,2],[10,27,0,0,0,3],[0,0,32,3,5,0],[0,0,6,34,0,0],[0,0,5,0,35,0],[0,5,0,0,0,35]]`.
  Main confusions: Coffee↔Vanilla (shared phenols) and Mint↔Lemon/Banana
  (shared terpenes) — chemically plausible, not random.
- **Intended uses:** demonstrating the sensor→classifier pipeline on simulated data.
- **Limitations:** synthetic accuracy says nothing about real sensors. A
  hardware classifier must be trained on real labelled recordings.
