import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
import pytest

from smell_lab import config as C
from smell_lab.chem.minimol import SmilesError
from smell_lab.history import log_run, read_history
from smell_lab.molecular import batch, mixture
from smell_lab.molecular.predict import ModelCompatibilityError, SmellPredictor
from smell_lab.molecular.similarity import SimilarityIndex, tanimoto_matrix
from smell_lab.repro import sha256_file

BUNDLE = C.SMELL_MODEL_DIR / "bundle.joblib"
needs_model = pytest.mark.skipif(not BUNDLE.exists(), reason="molecular bundle not trained")


def _predictor():
    return SmellPredictor.load()


def test_dataset_checksum_matches_pinned_value():
    assert sha256_file(C.RAW_CSV) == C.DATASET_SHA256


@needs_model
def test_predict_returns_all_138_labels_and_valid_values():
    p = _predictor()
    r = p.predict("COc1cc(C=O)ccc1O")          # vanillin
    assert r.valid and r.values.shape == (138,) and len(p.labels) == 138
    assert (r.values >= 0).all() and (r.values <= 1).all()
    assert r.formula == "C8H8O3" and abs(r.mol_weight - 152.149) < 0.03
    assert len(r.top(p.labels, 5)) == 5 and r.top(p.labels, 5)[0][1] >= r.top(p.labels, 5)[-1][1]


@needs_model
def test_vanillin_profile_is_sensible_for_a_known_odorant():
    p = _predictor()
    top = [l for l, _ in p.predict("COc1cc(C=O)ccc1O").top(p.labels, 10)]
    assert "vanilla" in top or "sweet" in top      # sanity check only; vanillin is in the training data


@needs_model
@pytest.mark.parametrize("bad", ["", "not a smiles", "C1CC", "[Xx]", "c"])
def test_invalid_smiles_returns_error_not_exception(bad):
    r = _predictor().predict(bad)
    assert not r.valid and r.error and r.values is None


@needs_model
def test_model_metadata_is_complete_and_honest():
    m = _predictor().meta
    for k in ("model_version", "featurizer", "feature_set", "model", "split", "threshold_chosen_on_val", "calibration",
              "test_metrics_scaffold", "test_ci95", "random_seed"):
        assert k in m
    assert m["split"]["strategy"] == "scaffold" and "builtin" in m["featurizer"]
    assert isinstance(m["calibration"]["outputs_are_calibrated_probabilities"], bool)


@needs_model
def test_model_loads_without_network_or_training(monkeypatch=None):
    import socket
    real = socket.socket
    class Blocked(real):
        def connect(self, *a, **k): raise OSError("network disabled in test")
    socket.socket = Blocked
    try:
        assert len(SmellPredictor.load().labels) == 138
    finally:
        socket.socket = real


@needs_model
def test_incompatible_featurizer_is_refused():
    import joblib
    b = joblib.load(BUNDLE)
    b["featurizer"] = "rdkit-morgan@x"
    with pytest.raises(ModelCompatibilityError):
        SmellPredictor(b)


@needs_model
def test_missing_model_gives_actionable_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="train-molecular"):
        SmellPredictor.load(tmp_path / "nope.joblib")


@needs_model
def test_bundle_checksum_matches_training_manifest():
    mf = C.MOL_ARTIFACTS / "summary.json"
    if not mf.exists():
        pytest.skip("no manifest")
    assert sha256_file(BUNDLE) == json.loads(mf.read_text())["bundle"]["sha256"]


def test_tanimoto_matrix_basic():
    a = np.array([[1, 1, 0, 0]]); b = np.array([[1, 1, 0, 0], [0, 0, 1, 1], [1, 0, 0, 0]])
    assert np.allclose(tanimoto_matrix(a, b), [[1.0, 0.0, 0.5]])


def test_similarity_search_finds_itself_and_reports_annotations():
    idx = SimilarityIndex.from_dataset()
    res = idx.search(idx.smiles[10], k=5)
    assert res[0]["tanimoto"] == pytest.approx(1.0) and len(res) == 5
    assert res[0]["tanimoto"] >= res[1]["tanimoto"] >= res[4]["tanimoto"]
    assert isinstance(res[0]["odor_annotations"], list) and res[0]["odor_annotations"]
    ex = idx.search(idx.smiles[10], k=3, exclude_exact=True)
    assert all(r["tanimoto"] < 0.9999 for r in ex)
    with pytest.raises(SmilesError):
        idx.search("not-a-smiles")


@needs_model
def test_batch_analysis_handles_invalid_and_empty_rows_and_exports_csv(tmp_path):
    csv = b"name,SMILES\nvanillin,COc1cc(C=O)ccc1O\nbad,not-a-smiles\nethanol,CCO\nblank,\n"
    df, col = batch.read_smiles_csv(csv)
    out, summ = batch.analyze(df, col, _predictor(), top_k=3)
    assert col == "SMILES" and summ["n_rows"] == 4 and summ["n_valid"] == 2 and summ["n_invalid"] == 2
    assert list(out["valid"]) == [True, False, True, False] and out.loc[1, "error"]
    out.to_csv(tmp_path / "o.csv", index=False)
    assert len(pd.read_csv(tmp_path / "o.csv")) == 4
    full, _ = batch.analyze(df, col, _predictor(), include_all_labels=True)
    assert full.shape[1] > 138


def test_batch_input_limits_and_errors():
    with pytest.raises(batch.BatchInputError, match="no SMILES column"):
        batch.read_smiles_csv(b"a,b\n1,2\n")
    with pytest.raises(batch.BatchInputError, match="no rows"):
        batch.read_smiles_csv(b"smiles\n")
    with pytest.raises(batch.BatchInputError, match="limit"):
        batch.read_smiles_csv(b"x" * (C.MAX_UPLOAD_BYTES + 1))
    big = "smiles\n" + "CCO\n" * (C.MAX_BATCH_ROWS + 1)
    with pytest.raises(batch.BatchInputError, match="row limit|rows exceeds"):
        batch.read_smiles_csv(big.encode())


def test_mixture_normalisation_rules():
    assert mixture.normalise([1, 3]).tolist() == [0.25, 0.75]
    assert mixture.normalise([-1, 2]).tolist() == [0.0, 1.0]
    with pytest.raises(ValueError):
        mixture.normalise([0, 0])


@needs_model
def test_mixture_prediction_interpolates_between_components():
    p = _predictor()
    a, b = "CC(C)CCOC(C)=O", "COc1cc(C=O)ccc1O"
    va, vb = p.predict(a).values, p.predict(b).values
    mix = p.predict_mixture([(a, 1.0), (b, 3.0)])
    assert np.allclose(mix["values"], 0.25 * va + 0.75 * vb)
    assert abs(sum(mix["weights"]) - 1) < 1e-12 and "unvalidated" in mix["caveat"]
    with pytest.raises(ValueError, match="invalid SMILES"):
        p.predict_mixture([(a, 1), ("zzz", 1)])
    sweep = mixture.ratio_sweep(p, a, b, steps=5)
    assert len(sweep) == 5 and sweep[0]["weight_b"] == 0.0 and sweep[-1]["weight_b"] == 1.0


def test_mixture_sensor_simulation_changes_with_ratio():
    a, b = "CC(C)CCOC(C)=O", "COc1cc(C=O)ccc1O"
    X1, _ = mixture.simulate_mixture_readings([a, b], [9, 1], n=50, seed=0)
    X2, _ = mixture.simulate_mixture_readings([a, b], [1, 9], n=50, seed=0)
    assert X1.shape == (50, 8) and np.abs(X1.mean(0) - X2.mean(0)).max() > 0.01
    Xs, _ = mixture.simulate_mixture_readings([a, b], [9, 1], n=50, seed=0)
    assert (Xs == X1).all()


def test_history_logs_without_inputs_by_default(tmp_path):
    path = tmp_path / "h.jsonl"
    log_run("predict", {"seed": 1}, {"top": "fruity"}, inputs={"smiles": "CCO"}, path=path)
    log_run("predict", {"seed": 2}, {"top": "x"}, store_inputs=True, inputs={"smiles": "CCO"}, path=path)
    h = read_history(path)
    assert len(h) == 2 and "inputs" not in h[0] and h[1]["inputs"]["smiles"] == "CCO"
    assert h[0]["model_version"] == C.MODEL_VERSION
