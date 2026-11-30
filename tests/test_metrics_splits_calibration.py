import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

from smell_lab.molecular import calibration as CAL
from smell_lab.molecular import metrics as M
from smell_lab.molecular import splits as SP
from smell_lab.molecular.models import OvRLogistic, TanimotoKNN, build_model


def _data(seed=1, n=400, L=12):
    rng = np.random.default_rng(seed)
    Y = (rng.random((n, L)) < 0.15).astype(int)
    Y[:, 3] = 0       # label with no positives
    Y[:, 4] = 1       # label with no negatives
    S = np.round(rng.normal(size=Y.shape) + 0.8 * Y, 1)   # rounded -> many ties on purpose
    return Y, S


def test_per_label_metrics_match_sklearn_including_ties():
    Y, S = _data()
    auc, ap = M.auc_per_label(Y, S), M.ap_per_label(Y, S)
    for l in range(Y.shape[1]):
        if Y[:, l].sum() in (0, len(Y)):
            assert np.isnan(auc[l])
            continue
        assert abs(auc[l] - roc_auc_score(Y[:, l], S[:, l])) < 1e-12
        assert abs(ap[l] - average_precision_score(Y[:, l], S[:, l])) < 1e-12
    assert np.isnan(ap[3]) and not np.isnan(ap[4])


def test_summary_reports_undefined_labels_instead_of_hiding_them():
    Y, S = _data()
    r = M.ranking_summary(Y, S)
    assert r["n_labels"] == 12 and r["n_labels_roc_auc_defined"] == 10 and r["n_labels_ap_defined"] == 11
    assert set(r["undefined_roc_auc_labels"]) == {3, 4}
    rows = M.per_label_table(Y, S, [f"l{i}" for i in range(12)])
    assert rows[3]["status"].startswith("undefined") and rows[3]["roc_auc"] is None


def test_micro_metrics_match_sklearn():
    Y, S = _data()
    r = M.ranking_summary(Y, S)
    assert abs(r["roc_auc_micro"] - roc_auc_score(Y.ravel(), S.ravel())) < 1e-12
    assert abs(r["ap_micro"] - average_precision_score(Y.ravel(), S.ravel())) < 1e-12


def test_threshold_metrics_confusion_identity():
    Y, S = _data()
    t = M.threshold_metrics(Y, (S > 1).astype(int))
    c = t["confusion_totals"]
    assert c["tp"] + c["fp"] + c["fn"] + c["tn"] == Y.size
    assert c["tp"] + c["fn"] == int(Y.sum())
    assert 0 <= t["f1_micro"] <= 1


def test_topk_retrieval_perfect_and_random():
    Y = np.eye(5, dtype=int)
    perfect = M.topk_retrieval(Y, Y.astype(float), ks=(1, 3))
    assert perfect["hit@1"] == 1.0 and perfect["mrr_first_true_label"] == 1.0
    Y2, S2 = _data()
    assert M.topk_retrieval(Y2, S2)["hit@10"] >= M.topk_retrieval(Y2, S2)["hit@1"]


def test_half_sample_ci_brackets_point_estimate_and_shrinks_with_n():
    Y, S = _data(n=600)
    r = M.half_sample_ci(Y, S, B=60)
    point = M.ranking_summary(Y, S)
    for k in ("roc_auc_macro", "roc_auc_micro", "ap_macro", "ap_micro"):
        assert r[k]["low"] <= point[k] <= r[k]["high"] and r[k]["B"] == 60
    Y2, S2 = _data(n=2400)
    w_small = r["roc_auc_macro"]["high"] - r["roc_auc_macro"]["low"]
    w_big = M.half_sample_ci(Y2, S2, B=60)["roc_auc_macro"]
    assert (w_big["high"] - w_big["low"]) < w_small


def test_half_sample_ci_is_deterministic_per_seed():
    Y, S = _data()
    assert M.half_sample_ci(Y, S, B=20, seed=3) == M.half_sample_ci(Y, S, B=20, seed=3)


def test_global_threshold_is_chosen_from_validation_only():
    Y, S = _data()
    t1 = M.pick_global_threshold(Y[:200], S[:200])
    Y_changed = Y.copy()
    Y_changed[200:] = 0
    assert M.pick_global_threshold(Y_changed[:200], S[:200]) == t1   # later rows cannot influence it


def test_scaffold_split_is_group_disjoint_and_complete():
    Y, _ = _data()
    keys = [f"g{i % 40}" for i in range(400)]
    sp = SP.scaffold_split(keys, Y, n_trials=40)
    all_idx = np.concatenate([sp.train, sp.val, sp.test])
    assert sorted(all_idx.tolist()) == list(range(400))
    rep = SP.split_report(sp, keys, Y, [f"l{i}" for i in range(12)])
    assert rep["group_overlap_counts"] == {"train&val": 0, "train&test": 0, "val&test": 0}
    assert rep["test_molecules_whose_group_is_in_train"] == 0
    assert len(rep["per_label_support"]) == 12


def test_random_split_leaks_groups_which_the_report_exposes():
    Y, _ = _data()
    keys = [f"g{i % 40}" for i in range(400)]
    rep = SP.split_report(SP.random_split(400, seed=3), keys, Y, [f"l{i}" for i in range(12)])
    assert rep["test_molecules_whose_group_is_in_train_fraction"] > 0.9


def test_splits_are_seed_reproducible():
    Y, _ = _data()
    keys = [f"g{i % 40}" for i in range(400)]
    a, b = SP.scaffold_split(keys, Y, seed=5, n_trials=20), SP.scaffold_split(keys, Y, seed=5, n_trials=20)
    assert (a.test == b.test).all()
    assert not (SP.random_split(400, seed=1).test == SP.random_split(400, seed=2).test).all()


def test_platt_calibration_reduces_ece_and_flags_pooled_labels():
    Y, S = _data(n=800)
    cal = CAL.PlattCalibrator(min_pos=10).fit(S[:400], Y[:400])
    assert cal.mode[3] == "pooled" and cal.mode[0] == "per_label"
    ece_cal = CAL.calibration_report(Y[400:], cal.transform(S[400:]))["ece_uniform_10bins"]
    ece_raw = CAL.calibration_report(Y[400:], CAL.sigmoid_scores(S[400:]))["ece_uniform_10bins"]
    assert ece_cal < ece_raw


def test_calibration_report_fields_and_brier_bounds():
    Y, S = _data()
    rep = CAL.calibration_report(Y, CAL.sigmoid_scores(S), Y.mean(0))
    assert 0 <= rep["brier_micro"] <= 1 and 0 <= rep["ece_uniform_10bins"] <= 1
    assert sum(b["n"] for b in rep["reliability_nonuniform"]) == Y.size


def test_models_fit_and_score_with_constant_labels():
    rng = np.random.default_rng(0)
    X = (rng.random((200, 30)) < 0.3).astype(np.float32)
    Y = (X[:, :5] > 0).astype(int)
    Y = np.hstack([Y, np.zeros((200, 1), dtype=int)])          # a label with no positives in train
    for name in ("lr_balanced", "lr_unweighted", "extra_trees", "random_forest", "tanimoto_knn"):
        s = build_model(name, n_bits=30).fit(X, Y).scores(X) if name == "tanimoto_knn" else build_model(name).fit(X, Y).scores(X)
        assert s.shape == (200, 6) and np.isfinite(s).all()
    lr = OvRLogistic().fit(X, Y)
    assert lr.scores(X)[:, 5].max() < -10                      # constant-negative label scored very low
    assert M.auc_per_label(Y[:, :5], lr.scores(X)[:, :5]).min() > 0.9


def test_knn_returns_label_of_exact_duplicate():
    X = np.eye(6, 2048, dtype=np.float32)
    Y = np.eye(6, dtype=int)
    s = TanimotoKNN(k=2, n_bits=2048).fit(X, Y).scores(X)
    assert (s.argmax(1) == np.arange(6)).all()
