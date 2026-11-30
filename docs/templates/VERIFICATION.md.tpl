# Verification status

What was **executed** in the authoring sandbox, with real outputs, and what was **not**. Nothing marked "not executed" should be described as working.

## Executed
| What | Command | Result |
|---|---|---|
| Unit + integration tests | `python tools/run_tests.py tests` (pytest-compatible shim; see below) | **{{n_tests_passed}} passed, {{n_tests_failed}} failed, {{n_tests_skipped}} skipped** (`artifacts/test_results.json`) |
| Smoke script | `python test_app.py` | {{test_app_line}} (`artifacts/test_app_output.txt`) |
| Byte-compile everything | `python -m compileall -q smell_lab tests scripts app.py test_app.py` | OK |
| Static unused-import scan (stand-in for Ruff F401) | custom AST script | 0 findings after cleanup |
| Molecular grid (30 configurations + stability + bundle) | `python -m smell_lab.cli train-molecular` | completed; resumable cache survived 4 sandbox restarts; results in `artifacts/molecular/` |
| E-nose experiments (7 classifiers × 2 regimes × 9 scenarios) | `python -m smell_lab.cli train-enose` | completed; `artifacts/enose/` |
| Explainer surrogate, odor map, checksum verify, CLI predict/similar | `python -m smell_lab.cli build-explainer / odor-map / verify / predict / similar` | completed |
| Streamlit pages | `tests/test_ui_smoke.py` (all 11 page functions run against `tests/streamlit_stub.py`, including the sniff and hardware dry-run paths) | pass - **stub only** |
| Clean-copy run | ZIP unzipped into an empty directory (feature cache rebuilt on first use), then `python -m smell_lab.cli verify`, `python test_app.py` and the whole suite | all passed with the same counts as above (offline; not a fresh virtualenv install - see below) |

The test files use plain pytest style (`pytest.raises`, `parametrize`, `skipif`, `tmp_path`); because pytest was not installed and there is no network, they were executed with a ~60-line compatible shim kept **outside** the project. Real `pytest -q` has not been run; expect equal results, and one extra parametrised AppTest group that only runs when Streamlit is installed.

## Not executed (blockers)
| Item | Why | What to do |
|---|---|---|
| RDKit back-end, RDKit Morgan features, Crippen logP / TPSA, cross-check of the built-in toolkit against RDKit | RDKit not installable (no network) | `pip install rdkit`; write/run a cross-check of formula, MW and ring counts over the dataset; train an RDKit-featurised bundle |
| Real Streamlit rendering, `AppTest`, screenshots | Streamlit not installed | `pip install -r requirements.txt && streamlit run app.py`; take screenshots yourself - **none are included** and none were fabricated |
| Ruff, mypy, `ruff format` | not installed | `pip install -r requirements-dev.txt && ruff check . && mypy` (expect to fix some findings; configs are in `pyproject.toml`) |
| Docker build, GitHub Actions | no Docker/GitHub access | `docker build .`; push to run CI |
| Clean `pip install` from an empty virtualenv | no network | run the Quick start on your machine |
| OpenPOM MPNN reproduction | no checkpoint/network | not claimed anywhere |
| UMAP odor map | `umap-learn` not installed | PCA used instead (documented) |
| Gradient-boosted trees for the molecular task | cost on 1 CPU core | not claimed |
| BME688 / ESP32 hardware, firmware compilation, official Bosch documentation | no hardware, no network | follow `docs/HARDWARE_GUIDE.md` validation checklist |
| v1 baseline: re-running v1 tests and inference on the six samples | needs RDKit | see `docs/TECHNICAL_AUDIT.md` |

## Defects found by the build's own checks (all fixed)
See `docs/ENGINEERING_DECISIONS.md`: inference class-order bug, pandas-3 NaN handling, degenerate bootstrap intervals, misleading calibration baseline for tree models, unused imports, plus the v1 documentation errors catalogued in the audit.

## Reproducing the numbers
`python -m smell_lab.cli train-molecular && python -m smell_lab.cli train-enose && python -m smell_lab.cli build-explainer && python -m smell_lab.cli odor-map && python scripts/make_reports.py` (about 15 minutes on one CPU core). Seeds, library versions and checksums are in `artifacts/*/manifest.json`. Re-training on a different scikit-learn version may change numbers slightly; the committed artifacts are the record.
