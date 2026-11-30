"""Dependency-light end-to-end smoke checks (no pytest needed):  python test_app.py

Mirrors the v1 `test_app.py` idea for the 2.0 package.  Exit code 0 only if every check passes.
"""
from __future__ import annotations

import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from smell_lab import config as C  # noqa: E402
from smell_lab.chem.minimol import is_valid_smiles, parse_smiles  # noqa: E402
from smell_lab.enose.compounds import load_recipes  # noqa: E402
from smell_lab.enose.inference import NoseModel  # noqa: E402
from smell_lab.enose.simulator import RANDOMIZED, make_dataset, simulate_recipe  # noqa: E402
from smell_lab.hardware.protocol import make_v2_line, parse_line  # noqa: E402
from smell_lab.hardware.recorder import SessionMeta, SimulatedDevice, record_session  # noqa: E402
from smell_lab.molecular import batch, mixture  # noqa: E402
from smell_lab.molecular.predict import SmellPredictor  # noqa: E402
from smell_lab.molecular.similarity import SimilarityIndex  # noqa: E402
from smell_lab.repro import sha256_file  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail and not ok else ""))


def main() -> int:
    check("dataset checksum pinned", sha256_file(C.RAW_CSV) == C.DATASET_SHA256)
    check("valid SMILES vanillin", is_valid_smiles("COc1cc(C=O)ccc1O"))
    check("invalid SMILES rejected", not is_valid_smiles("not-a-smiles") and not is_valid_smiles(""))
    m = parse_smiles("COc1cc(C=O)ccc1O")
    check("formula/MW vanillin", m.formula() == "C8H8O3" and abs(m.mol_weight() - 152.149) < 0.03)

    p = SmellPredictor.load()
    r = p.predict("COc1cc(C=O)ccc1O")
    check("model loads offline, 138 labels", len(p.labels) == 138 and r.valid and r.values.shape == (138,))
    check("values in [0,1]", bool((r.values >= 0).all() and (r.values <= 1).all()))
    check("invalid input returns error object", not p.predict("zzz").valid)
    check("model metadata complete", all(k in p.meta for k in ("featurizer", "split", "calibration", "test_metrics_scaffold")))
    mix = p.predict_mixture([("CC(C)CCOC(C)=O", 1), ("COc1cc(C=O)ccc1O", 1)])
    check("mixture weights normalised", abs(sum(mix["weights"]) - 1) < 1e-9)

    idx = SimilarityIndex.from_dataset()
    hit = idx.search(idx.smiles[3], k=3)
    check("similarity finds query itself first", hit[0]["tanimoto"] > 0.9999)
    df, col = batch.read_smiles_csv(b"smiles\nCCO\nbad\n")
    out, summ = batch.analyze(df, col, p)
    check("batch handles invalid rows", summ["n_valid"] == 1 and summ["n_invalid"] == 1)

    R = load_recipes(C.SAMPLES_JSON)
    check("six recipes", list(R) == C.SAMPLE_LABELS)
    a, _ = simulate_recipe(R["Coffee"]["features"], R["Coffee"]["weights"], 5, np.random.default_rng(1))
    b, _ = simulate_recipe(R["Coffee"]["features"], R["Coffee"]["weights"], 5, np.random.default_rng(1))
    check("simulator reproducible, shape (5,8), in [0,1]", a.shape == (5, 8) and (a == b).all() and a.min() >= 0 and a.max() <= 1)
    nose = NoseModel.load()
    ok_all = True
    for name in R:
        X, y, h = make_dataset({name: R[name]}, 20, 99, replace(RANDOMIZED, n_sniffs=5))
        preds = nose.predict(X, h)
        ok_all &= all(("prediction" in q and "confidence_score" in q) for q in preds)
    check("e-nose predicts all six samples", ok_all)
    check("e-nose abstains on extreme input", nose.predict(np.full((1, 8), 0.99), np.array([50.0]))[0]["rejected"])

    check("serial v2 line parses", parse_line(make_v2_line(1, 0, 24.0, 40.0, 1000.0, [4e4, 3e4, 2e4, 1e4])).reading.valid)
    check("error sentinel (-1) is invalid", not parse_line("1,24.5,45.0,1008.0,-1,32000,25000,20000").reading.valid)
    with tempfile.TemporaryDirectory() as td:
        s = record_session(SimulatedDevice(12, seed=0), SessionMeta("t", "Test", mode="simulated_device"), Path(td), 12)
        check("simulated recording completes", s["complete"] and s["counters"]["valid_rows"] == 12)
    check("verify: artifacts present", (C.SMELL_MODEL_DIR / "bundle.joblib").exists() and (C.NOSE_MODEL_DIR / "bundle.joblib").exists())
    mf = json.loads((C.MOL_ARTIFACTS / "summary.json").read_text())["bundle"]["sha256"]
    check("molecular bundle matches manifest checksum", sha256_file(C.SMELL_MODEL_DIR / "bundle.joblib") == mf)
    try:
        import streamlit  # noqa: F401
        check("streamlit importable", True)
    except ImportError:
        print("[SKIP] streamlit not installed (UI checks skipped)")

    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed" + (f"; FAILED: {failed}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
