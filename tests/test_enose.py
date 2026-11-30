import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pytest

from smell_lab import config as C
from smell_lab.enose import pipeline as PL
from smell_lab.enose.compounds import OOD_COMPOUNDS, load_recipes, sensor_features
from smell_lab.enose.simulator import NARROW, RANDOMIZED, make_dataset, simulate_recipe
from smell_lab.enose.uncertainty import UNKNOWN, AbstentionRule, NoveltyDetector

RECIPES = load_recipes(C.SAMPLES_JSON)


def test_six_recipes_with_normalised_weights():
    assert list(RECIPES) == C.SAMPLE_LABELS
    for r in RECIPES.values():
        assert abs(r["weights"].sum() - 1) < 1e-9 and r["features"].shape == (len(r["smiles"]), 8)


def test_sensor_features_bounded_and_deterministic():
    f = np.array(sensor_features("COc1cc(C=O)ccc1O"))
    assert f.shape == (8,) and (f >= 0).all() and (f <= 1).all()
    assert sensor_features("CCO") == sensor_features("OCC")
    assert sensor_features("CS") [5] > 0 and sensor_features("CCN")[4] > 0     # sulfur / nitrogen channels respond


def test_channel_weights_do_not_saturate_nominal_responses():
    X, _, _ = make_dataset(RECIPES, 50, 1, NARROW)
    assert X.max() <= 1.0 and X.mean() < 0.85


def test_simulator_shape_range_and_seed_reproducibility():
    r = RECIPES["Coffee"]
    a, _ = simulate_recipe(r["features"], r["weights"], 30, np.random.default_rng(3))
    b, _ = simulate_recipe(r["features"], r["weights"], 30, np.random.default_rng(3))
    c, _ = simulate_recipe(r["features"], r["weights"], 30, np.random.default_rng(4))
    assert a.shape == (30, 8) and (a >= 0).all() and (a <= 1).all()
    assert (a == b).all() and not (a == c).all()


def _mean_resp(cfg, n=600, seed=0, name="Coffee"):
    r = RECIPES[name]
    return simulate_recipe(r["features"], r["weights"], n, np.random.default_rng(seed), cfg)


def test_humidity_raises_polar_channels():
    lo, _ = _mean_resp(replace(NARROW, humidity_range=(20, 20)))
    hi, _ = _mean_resp(replace(NARROW, humidity_range=(80, 80)))
    assert (hi.mean(0) - lo.mean(0))[2] > 0.03 and abs((hi.mean(0) - lo.mean(0))[1]) < 0.02   # ch3 polar vs ch2 non-polar


def test_noise_level_controls_spread():
    quiet, _ = _mean_resp(replace(NARROW, noise_sigma_range=(0.01, 0.01)))
    loud, _ = _mean_resp(replace(NARROW, noise_sigma_range=(0.15, 0.15)))
    assert loud.std(0).mean() > 3 * quiet.std(0).mean()


def test_drift_moves_baseline_late_in_timeline_only():
    base = replace(NARROW, drift_scale=0.2, noise_sigma_range=(0.0, 0.0), humidity_range=(50.0, 50.0))
    early, _ = _mean_resp(replace(base, drift_time_range=(0.0, 0.0)))
    late, _ = _mean_resp(replace(base, drift_time_range=(1.0, 1.0)))
    assert early.std(0).mean() < 1e-9 and late.std(0).mean() > 0.05


def test_mixture_ratio_variation_and_partial_removal_change_signals():
    quiet = replace(NARROW, noise_sigma_range=(0, 0), humidity_range=(50.0, 50.0))
    fixed, _ = _mean_resp(quiet)
    varied, _ = _mean_resp(replace(quiet, ratio_sigma=0.8))
    assert fixed.std(0).mean() < 1e-9 and varied.std(0).mean() > 0.01
    r = RECIPES["Coffee"]
    full, _ = simulate_recipe(r["features"], r["weights"], 100, np.random.default_rng(0), quiet)
    cut, _ = simulate_recipe(r["features"], r["weights"], 100, np.random.default_rng(0), quiet, drop_minor=2)
    assert np.abs(full.mean(0) - cut.mean(0)).max() > 0.01


def test_humidity_reading_is_noisy_measurement_of_latent_humidity():
    _, meta = _mean_resp(RANDOMIZED)
    assert abs((meta["humidity_measured"] - meta["humidity"]).std() - 1.5) < 0.3


def test_multi_sniff_averaging_reduces_noise():
    one, _ = _mean_resp(replace(NARROW, n_sniffs=1))
    ten, _ = _mean_resp(replace(NARROW, n_sniffs=10))
    assert ten.std(0).mean() < 0.5 * one.std(0).mean()


def test_scenarios_are_unknown_flagged_and_use_independent_streams():
    sc = PL.build_scenarios(RECIPES)
    assert sc["novel_mixtures"]["unknown"] and sc["out_of_distribution"]["unknown"] and not sc["standard"]["unknown"]
    assert set(sc) >= {"standard", "increased_noise", "humidity_shift", "sensor_drift", "mixture_ratio_shift",
                       "partial_component_removal", "novel_mixtures", "out_of_distribution"}
    Xtr, _, _ = make_dataset(RECIPES, 20, PL.SEEDS["train_randomized"], RANDOMIZED)
    assert not np.isclose(sc["standard"]["X"][:20], Xtr[:20]).all()
    seeds = list(PL.SEEDS.values())
    assert len(seeds) == len(set(seeds))
    assert sc["humidity_shift"]["hum"].min() > 70       # genuinely outside the 20-80 %RH training range
    assert set(sc["out_of_distribution"]["y"]).isdisjoint(set(RECIPES))


def test_ood_compounds_all_parse():
    assert all(len(sensor_features(s)) == 8 for s in OOD_COMPOUNDS.values())


def test_abstention_thresholds_come_from_validation_quantiles():
    rng = np.random.default_rng(0)
    conf, nov = rng.uniform(0.3, 1, 5000), rng.chisquare(8, 5000)
    rule = AbstentionRule(0.05).fit(conf, nov)
    frr = rule.reject(conf, nov).mean()
    assert 0.03 < frr < 0.06
    assert rule.reject(np.array([0.0]), np.array([0.0]))[0] and rule.reject(np.array([1.0]), np.array([1e6]))[0]
    assert not rule.reject(np.array([0.99]), np.array([1.0]))[0]


def test_novelty_detector_scores_far_points_higher():
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(0, 1, (200, 4)), rng.normal(5, 1, (200, 4))])
    y = np.array(["a"] * 200 + ["b"] * 200)
    nd = NoveltyDetector().fit(X, y)
    assert nd.score(np.full((1, 4), 20.0))[0] > 10 * nd.score(np.zeros((1, 4)))[0]


def test_trained_nose_bundle_predicts_with_abstention_and_validates_input():
    from smell_lab.enose.inference import NoseModel
    path = C.NOSE_MODEL_DIR / "bundle.joblib"
    if not path.exists():
        pytest.skip("e-nose bundle not trained")
    nose = NoseModel.load(path)
    X, y, h = make_dataset(RECIPES, 5, 123, replace(RANDOMIZED, n_sniffs=5))
    out = nose.predict(X, h)
    assert len(out) == 30 and all(o["prediction"] in nose.classes + [UNKNOWN] for o in out)
    assert (np.mean([o["forced_choice"] == t for o, t in zip(out, y)])) > 0.6      # chance is 1/6; label order must match estimator
    far = nose.predict(np.full((1, 8), 0.99), np.array([50.0]))[0]
    assert far["rejected"] and far["prediction"] == UNKNOWN
    with pytest.raises(ValueError):
        nose.predict(np.zeros((1, 5)))
    with pytest.raises(ValueError):
        nose.predict(np.full((1, 8), np.nan))
    assert "SIMULATION" in out[0]["note"]
