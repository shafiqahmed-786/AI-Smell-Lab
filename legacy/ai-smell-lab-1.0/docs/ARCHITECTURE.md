# Architecture

```mermaid
flowchart LR
    A[User: Streamlit app.py] --> B[Sniff Lab]
    B --> C[sensor.py: 8 virtual channels]
    C --> D[train_nose.py: RandomForest]
    D --> E[nose_classifier.joblib]
    B --> F[smell_model.py: fingerprint baseline]
    F --> G[train_smell_model.py]
    G --> H[smell_baseline.joblib]
    I[data/raw curated_GS_LF_merged_4983.csv] --> J[scripts/preprocess_data.py]
    J --> K[data/processed/cleaned_molecules.csv]
    K --> G
    L[samples.json: 6 samples] --> B
    M[hardware/bme688_esp32: optional BME688+ESP32] -.-> N[sensor_hardware.py: disabled until verified]
```

```mermaid
sequenceDiagram
    participant U as User
    participant App as app.py (Sniff Lab)
    participant S as sensor.py
    participant RF as Random Forest
    participant M as smell_model.py
    U->>App: Select sample, press Sniff
    App->>S: simulate_sniff(molecules, seed)
    S-->>App: sensor_1..8 + humidity
    App->>RF: predict(sensor vector)
    RF-->>App: smell class + vote shares
    App->>M: predict_sample_smell(molecules)
    M-->>App: per-ingredient 138 scores, weighted aggregate top-5
    App-->>U: Sections A–D (sensors, nose prediction, molecular description, explanation)
```

## Modules

| File | Responsibility |
|---|---|
| `config.py` | Paths, seeds, constants (single source of truth) |
| `smell_model.py` | SMILES validation, features, fingerprint baseline inference |
| `train_smell_model.py` | Trains baseline on cleaned OpenPOM data, writes metrics |
| `sensor.py` | 8-channel simulator (noise, humidity, seed) |
| `train_nose.py` | Generates 1,200 synthetic sniffs, trains Random Forest |
| `sensor_hardware.py` | Optional BME688 serial adapter (Real Sensor Mode disabled by default) |
| `app.py` | Streamlit UI, 5 pages, cached model loading, no retraining on open |
| `scripts/` | download / validate / preprocess dataset |
| `tests/` + `test_app.py` | pytest suite + standalone runner |

## Key design decisions (Phase 1, verified 17 Nov 2026)

1. **Original OpenPOM MPNN not used.** It requires DeepChem nightly + torch 2.4
   CUDA + DGL + Python 3.10, and `examples/example_model.pt` in the cloned repo
   is a 133-byte Git LFS pointer (`oid sha256:75d31589…`, size 25,106,412), not a
   real checkpoint. Installing that stack on Python 3.12 / CPU-only was not
   reliable, so the brief's documented CPU fallback is used and labelled as such
   everywhere.
2. **No torch / deepchem / dgl installed.** Only rdkit, scikit-learn, streamlit,
   plotly, pandas, numpy, joblib, pytest.
3. **Sensor response is clipped-linear, not saturating-sigmoid.** The first
   simulator version used `sigmoid(raw*2.2)`, which compressed every channel to
   0.78–0.98 and gave nose accuracy 0.49 (noise-dominated). Switching to
   `clip(weighted sum, 0, 1)` preserved between-mixture differences and gave
   0.808 accuracy. This is a simulator design change, recorded honestly here.
4. **Split by deduplicated canonical SMILES** (preprocessing dedupes; the
   train/test split is a fixed-seed random split over deduplicated rows), so no
   molecule appears in both train and test.
