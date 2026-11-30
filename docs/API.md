# HTTP API (v1)

Base URL `http://127.0.0.1:8000/api/v1`. JSON in, JSON out. The same contract is served by the FastAPI app (`api/main.py`, interactive docs at `/docs` and `/openapi.json`) and by the dependency-free fallback server (`python -m api.stdlib_server`); `api/tests/test_api.py` runs every assertion against both when FastAPI is installed.

Business logic lives in **`api/services.py`**, which wraps the existing `smell_lab` modules (`SmellPredictor`, `NoseModel`, `SimilarityIndex`, `smell_lab.molecular.batch`, `mixture`, the hardware protocol/recorder). Nothing scientific is re-implemented in the API or in JavaScript; models are loaded once at start-up (thread-safe singletons) and every path resolves from the package location, not the working directory.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | component load state, artifact presence, versions |
| GET | `/overview` | dataset + model + benchmark summary read from artifacts |
| GET | `/samples` | the six preset recipes |
| POST | `/sniff` | `{sample, sniffs 1-10, seed}` → simulated 8 channels, e-nose verdict (with abstention), molecular mixture profile |
| POST | `/molecules/predict` | `{smiles, top_k, similar_k, explain_label?}` → properties, 138-descriptor ranking, atom–bond graph, attribution, neighbours |
| POST | `/molecules/batch` | multipart `file` (CSV ≤ 10 MB, ≤ 5,000 rows), `top_k`, `include_all`, `column?` → summary, preview rows, CSV text; nothing stored |
| POST | `/mixtures/predict` | `{components[1-12]{name,smiles,weight}, sniffs, seed, n_readings}` → profile, per-compound values, simulated sensors, ratio sweep |
| POST | `/molecules/similarity` | `{smiles, k, exclude_exact}` → Tanimoto neighbours |
| GET | `/odor-map` | PCA coordinates, clusters, labels, summary (from `artifacts/odormap`) |
| POST | `/enose/simulate` | `{sample, condition, sniffs, n_obs, seed}` → accuracy, abstention, distribution, sensor means |
| GET | `/enose/results` | recorded held-out stress tests, confusion matrix, sniff averaging |
| GET | `/research` | all configurations, stability, calibration, per-label metrics, manifests |
| GET | `/hardware/status` | ports, readiness gate, heater profile (never claims a connected device) |
| POST | `/hardware/dry-run` | simulated-device acquisition with fault injection (never counts as real data) |
| GET | `/history?limit=` | local experiment history (no accounts, no raw inputs) |

## Errors
Every failure has the same shape and an `X-Request-ID` header:
```json
{"error": {"code": "invalid_smiles", "message": "Invalid SMILES: unclosed ring: 'C1CC'", "details": {"field": "smiles"}, "request_id": "9f2c1a7b3d10"}}
```
Codes: `invalid_smiles`, `invalid_parameter`, `invalid_weight`, `unknown_sample`, `unknown_condition`, `unknown_descriptor`, `invalid_upload` (413 for oversize), `invalid_json`, `validation_error` (FastAPI/Pydantic), `model_unavailable` (503), `artifact_missing` (503), `not_found`, `method_not_allowed`, `internal_error` (no traceback is returned). CORS allows `http://localhost:3000` and `http://127.0.0.1:3000` (override with `SMELL_LAB_CORS_ORIGINS`).

## Values you must read carefully
* `value_kind` is `calibrated_probability` only when the model's aggregate calibration rule passed; otherwise values are `model_score`. Descriptors with `pooled_calibration: true` use a pooled calibrator and are individually unverified.
* Every sensor response carries `status: "simulation"`. The BME688 path is `hardware_validated: false`, `device_connected: false`.
* Weights in mixture requests are model inputs, not validated concentrations.
