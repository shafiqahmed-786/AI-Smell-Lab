import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sensor import average_readings, readings_to_vector, simulate_sniff, simulate_sniff_repeated

MOLS = [{"smiles": "COc1cc(C=O)ccc1O", "weight": 1.0}]


def test_eight_channels():
    r = simulate_sniff(MOLS, seed=1)
    assert len([k for k in r if k.startswith("sensor_")]) == 8
    assert "humidity" in r
    assert all(0.0 <= v <= 1.0 for k, v in r.items() if k.startswith("sensor_"))


def test_seed_reproducible_and_noise_varies():
    assert simulate_sniff(MOLS, seed=42) == simulate_sniff(MOLS, seed=42)
    assert simulate_sniff(MOLS, seed=42) != simulate_sniff(MOLS, seed=7)


def test_humidity_range():
    for seed in range(20):
        assert 30.0 <= simulate_sniff(MOLS, seed=seed)["humidity"] <= 70.0


def test_vector_and_mixture():
    r = simulate_sniff(
        [{"smiles": "COc1cc(C=O)ccc1O", "weight": 0.5}, {"smiles": "CCO", "weight": 0.5}], seed=3
    )
    assert len(readings_to_vector(r)) == 8


def test_average_readings_is_mean():
    rs = [simulate_sniff(MOLS, seed=s) for s in (1, 2, 3)]
    avg = average_readings(rs)
    assert avg["sensor_1"] == round(sum(r["sensor_1"] for r in rs) / 3, 4)
    assert avg["n_sniffs"] == 3
    assert all(0.0 <= avg[f"sensor_{i+1}"] <= 1.0 for i in range(8))


def test_repeated_sniff_reproducible():
    a = simulate_sniff_repeated(MOLS, n=5, seed=42)
    b = simulate_sniff_repeated(MOLS, n=5, seed=42)
    assert a == b
    assert len(a["sniffs"]) == 5
    assert a["n_sniffs"] == 5
    assert len(readings_to_vector(a)) == 8
