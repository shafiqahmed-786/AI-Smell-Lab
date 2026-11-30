import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from smell_model import (
    calculate_molecular_features,
    load_smell_model,
    predict_molecule_smell,
    validate_smiles,
)


def test_valid_and_invalid_smiles():
    assert validate_smiles("COc1cc(C=O)ccc1O")[0]
    assert not validate_smiles("not_a_smiles")[0]
    assert not validate_smiles("")[0]


def test_features():
    f = calculate_molecular_features("COc1cc(C=O)ccc1O")
    assert abs(f["molecular_weight"] - 152.15) < 1.0
    assert f["formula"] == "C8H8O3"


def test_prediction_138_outputs():
    model, labels = load_smell_model()
    assert len(labels) == 138
    res = predict_molecule_smell("CCO")
    assert len(res["predictions"]) == 138
    assert len(res["top_descriptors"]) == 5
    assert res["top_descriptors"][0]["score"] >= res["top_descriptors"][-1]["score"]
