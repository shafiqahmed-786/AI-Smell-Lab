# Architecture

Single Python package (`smell_lab`), one Streamlit app, no services. Everything runs on CPU and loads models offline.

## Module map
```mermaid
flowchart LR
  subgraph chem[smell_lab.chem]
    MM[minimol: SMILES graph, ECFP-style fingerprint, scaffold keys]
    DS[descriptors: core / extended / functional groups]
  end
  subgraph mol[smell_lab.molecular]
    FZ[featurize + cache] --> SP[splits: random / scaffold]
    SP --> TR[train: grid, calibration, bundle]
    TR --> ME[metrics + bootstrap CI]
    TR --> CA[calibration: Platt, Brier, ECE]
    PR[predict] --> EX[explain]
    SI[similarity] ; OM[odormap] ; BA[batch] ; MX[mixture]
  end
  subgraph en[smell_lab.enose]
    CP[compounds] --> SM[simulator v2: domain randomisation]
    SM --> EP[pipeline: regimes, scenarios] --> UN[uncertainty: novelty + abstention]
    IN[inference]
  end
  subgraph hw[smell_lab.hardware]
    PT[protocol: v1/v2 parse, CRC8] --> RC[recorder: sessions, faults, reconnect] --> RD[readiness gate]
  end
  MM --> FZ
  DS --> FZ
  MM --> SI
  SM --> MX
  TR --> ART[(artifacts/ + models/)]
  EP --> ART
  ART --> UI[app.py + smell_lab.ui]
  PR --> UI
  IN --> UI
  RC --> UI
```

## Data flow - training (molecular)
`data/raw CSV (SHA256 pinned)` → `featurize_smiles_list` (fingerprint bits, descriptors, scaffold keys, graph hashes; cached as `.npz` keyed by dataset hash + featurizer version) → `random_split` / `scaffold_split` → scaler fitted on **train** → model grid → scores on val/test → threshold + Platt on **val** → test metrics + bootstrap CI → select by **val** macro AP → refit selected config on scaffold-train → `bundle.joblib` (model, scaler, calibrator, labels, threshold, metadata) + manifests.

## Data flow - inference
SMILES → `parse_smiles` (validation, typed error) → fingerprint + descriptors → `assemble` with the bundle's scaler → model scores → Platt → values. The bundle records its featurizer (`builtin-ecfp4-2048@1.0.0`); a mismatch raises `ModelCompatibilityError` instead of silently mixing back-ends.

## Electronic-nose flow
recipe (samples.json) → per-molecule graph features (8 documented proxies) → mixture feature vector → **simulator**: composition jitter, concentration, humidity, device gain/baseline, drift, background, noise (optionally averaged over sniffs) → classifier → `AbstentionRule(confidence, novelty)` → label or *Unknown / Insufficient confidence*. Simulation mode only; the hardware path is a different representation.

## Hardware flow (separate representation)
ESP32 firmware v2 → serial lines with sequence number, status bits, CRC8 → `parse_line` → `record_session` (labelled CSV + JSON sidecar, counters for garbled/timeout/disconnect/gaps) → `readiness.real_classification_enabled` (gate). Three modes: simulation, hardware acquisition, real-sensor training (blocked by the gate).

## Back-end contract
`builtin` (always available, used for all shipped numbers) and `rdkit` (optional, drawing/cross-checks only in this build). A model's metadata names its back-end; the two are never mixed in one model.

## Deployment shapes
Local `streamlit run app.py`, Docker (CPU), or a Streamlit-compatible host; see [DEPLOYMENT.md](DEPLOYMENT.md).
