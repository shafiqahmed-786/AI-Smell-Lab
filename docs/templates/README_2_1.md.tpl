# AI Smell Lab 2.1

**Molecular odor prediction and electronic-nose simulation — now with a research-grade web interface.**
Next.js + React + TypeScript frontend · FastAPI backend · the unchanged Python ML engine · CPU-only, offline.

![Sniff Lab, day mode](docs/screenshots/04-sniff-lab-coffee.png)

AI Smell Lab ranks 138 odor descriptors for a molecule, finds similar reference molecules, builds mixtures and — in a separate, **simulated** engine — classifies electronic-nose readings under realistic nuisance variation, abstaining when it should. Version 2.1 replaces the Streamlit interface with a purpose-designed web application; **no model, feature extractor, calibration or evaluation result was changed** (see [What is new](#what-is-new-in-21)).

> **Read this first — what was and was not verified.** The sandbox this was built in had no network, so `next`, `fastapi`, Recharts and friends could not be installed. The UI source is a Next.js App Router project, but it was exercised in a real Chromium by bundling the *same* React/TypeScript source with esbuild (small shims for `next/link` and `next/navigation`) against the real Python models served by the dependency-free API server. **`next build`/`next dev`, the FastAPI app, and the Windows scripts have not been run.** Details: [docs/VERIFICATION_2_1.md](docs/VERIFICATION_2_1.md).

## Quick start

**Windows** (Python 3.11+ and Node.js 20+ on PATH)
```bat
setup.bat      :: once: venv, pip install, npm install + build, artifact checks
run.bat        :: API http://127.0.0.1:8000 (docs: /docs)  +  UI http://localhost:3000
stop.bat
```
`setup.ps1` is the PowerShell equivalent; `run.bat dev` starts the Next.js dev server.

**Linux / macOS**
```bash
./setup.sh && ./run.sh        # ./stop.sh to stop
```
No `package-lock.json` is committed (generating one needs the npm registry), so the first `setup` runs `npm install` and creates it.

## The eleven sections

| | |
|---|---|
| **Home** — research overview built from live artifacts: dataset scale, benchmark, simulated e-nose status, the reference space | **Sniff Lab** — pick a recipe → simulated 8-channel response → e-nose verdict (or abstention) → molecular profile |
| ![home](docs/screenshots/01-home-day.png) | ![sniff](docs/screenshots/04-sniff-lab-coffee.png) |
| **Molecule Explorer** — SMILES → properties, 138-descriptor ranking, model attribution, neighbours | **Batch Analyzer** — CSV upload, validation, ranking, CSV/JSON export |
| ![molecules](docs/screenshots/06-molecule-explorer.png) | ![batch](docs/screenshots/07-batch-analyzer.png) |
| **Mixture Lab** — compose, reweight, live profile, simulated sensors, ratio sweep | **Odor Map** — 4,983 reference molecules, cluster filter, hover/select |
| ![mixtures](docs/screenshots/08-mixture-lab.png) | ![map](docs/screenshots/10-odor-map.png) |
| **Electronic Nose** — stress the simulated array; recorded held-out stress tests | **Research Dashboard** — random vs scaffold, calibration, per-label, manifests |
| ![enose](docs/screenshots/11-electronic-nose.png) | ![research](docs/screenshots/12-research-dashboard.png) |
| **Hardware Lab** — BME688/ESP32 readiness, dry run, honest status | **Molecular Similarity** and **About & Limitations** |
| ![hardware](docs/screenshots/14-hardware-lab.png) | ![similarity](docs/screenshots/09-molecular-similarity.png) |

Night mode (designed, not inverted) and mobile: [home night](docs/screenshots/02-home-night.png) · [sniff night](docs/screenshots/05-sniff-lab-coffee-night.png) · [mobile home](docs/screenshots/16-mobile-home.png) · [mobile sniff, night](docs/screenshots/17-mobile-sniff-night.png) · [tablet research](docs/screenshots/18-tablet-research.png). Screenshots are of the running application and are regenerated with `node frontend/scripts/capture-screenshots.mjs`.

## What is new in 2.1
* **Frontend:** Next.js App Router + React + TypeScript (strict) + Tailwind v4; custom design system ([docs/FRONTEND_DESIGN.md](docs/FRONTEND_DESIGN.md)); light default with persisted day/night/system theme and no flash; responsive from phone to wide desktop; accessible controls, keyboard navigation, reduced-motion support.
* **Backend:** `api/` exposes 15 endpoints over the existing modules — one framework-agnostic service layer, served by FastAPI (`api/main.py`) or a dependency-free fallback server; structured errors, request IDs, upload limits, CORS, models loaded once ([docs/API.md](docs/API.md)).
* **Untouched:** trained bundles, feature extraction, calibration, similarity, batch, mixture and e-nose logic, artifacts, hardware protocol. The Streamlit UI still runs (`requirements-legacy-ui.txt`, `streamlit run app.py`).
* **Deviations from the brief, on purpose:** Recharts, Lucide, Framer Motion, Radix and React Hook Form are not used (not installable/testable offline) — charts, icons, dialogs and motion are in-house, forms use zod. See the design doc.

## Results shown in the UI (generated from artifacts; scaffold-held-out test)
| Metric | Deployed model (`{{sel_model}}`, `{{sel_fs}}`) |
|---|---|
| Macro ROC-AUC | **{{sel_scaf_auc_macro}}** (95% interval {{sel_scaf_auc_macro_ci}}) |
| Macro average precision | **{{sel_scaf_ap_macro}}** (95% interval {{sel_scaf_ap_macro_ci}}) |
| Same model, random split | {{sel_rand_auc_macro}} / {{sel_rand_ap_macro}} |

The molecular model is a lightweight built-in fingerprint baseline, **not** the OpenPOM MPNN. The electronic nose is **simulated** (standard scenario accuracy {{nose_std_acc}}, hardest scenario `{{nose_worst_scenario}}` {{nose_worst_acc}}). The BME688/ESP32 path has not been validated on hardware. Full numbers and protocols: [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md).

## Verification summary
| Check | Result |
|---|---|
| Python tests: ML engine (`tests/`) | {{v21_py_core_passed}} passed, {{v21_py_core_failed}} failed, {{v21_py_core_skipped}} skipped |
| Python tests: API contract (`api/tests`, stdlib server; FastAPI suite skipped) | {{v21_py_api_passed}} passed, {{v21_py_api_failed}} failed, {{v21_py_api_skipped}} skipped |
| Frontend unit tests (`node:test`) | {{v21_unit_passed}} passed, {{v21_unit_failed}} failed |
| Real-browser E2E (Playwright, Chromium {{v21_chromium}}) against the real API and models | {{v21_e2e_passed}} passed, {{v21_e2e_failed}} failed |
| Strict TypeScript check / JSX lint (minimal React typings) | {{v21_typecheck}} / {{v21_lint}} |
| `next build`, `next lint`, FastAPI app, Ruff, mypy, Windows scripts, Docker | **not run** (see VERIFICATION_2_1.md) |

## Repository map
`api/` FastAPI app, service layer, fallback server, tests · `frontend/` Next.js app, harness, tests, screenshot script · `smell_lab/` Python ML engine (unchanged) · `models/`, `artifacts/`, `data/` · `docs/` · `legacy/` v1 · `setup.* run.* stop.*`.

## Documentation
[API](docs/API.md) · [Architecture 2.1](docs/ARCHITECTURE_2_1.md) · [Frontend design system](docs/FRONTEND_DESIGN.md) · [Deployment](docs/DEPLOYMENT_2_1.md) · [Verification](docs/VERIFICATION_2_1.md) · [ML engine README (2.0)](docs/README_2_0.md) · [Model cards](docs/MODEL_CARD.md) · [Evaluation](docs/EVALUATION_REPORT.md) · [Dataset](docs/DATASET.md) · [Limitations](docs/LIMITATIONS.md) · [Hardware guide](docs/HARDWARE_GUIDE.md)

## Data & licence
Code: MIT (proposed — confirm before publishing). Data: OpenPOM / GoodScents / Leffingwell; check upstream terms before redistributing ([docs/DATASET.md](docs/DATASET.md)).
