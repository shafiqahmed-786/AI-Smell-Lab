import json
import sys
from pathlib import Path

import joblib

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import NOSE_METADATA, NOSE_MODEL, SAMPLE_LABELS
from sensor import readings_to_vector, simulate_sniff


def test_classifier_loads_and_predicts():
    assert NOSE_MODEL.exists()
    clf = joblib.load(NOSE_MODEL)
    r = simulate_sniff([{"smiles": "COc1cc(C=O)ccc1O", "weight": 1.0}], seed=5)
    assert clf.predict(readings_to_vector(r).reshape(1, -1))[0] in SAMPLE_LABELS


def test_metadata_structure():
    meta = json.loads(NOSE_METADATA.read_text())
    assert meta["labels"] == SAMPLE_LABELS
    assert len(meta["feature_order"]) == 8
    assert 0.0 <= meta["accuracy"] <= 1.0
    assert len(meta["confusion_matrix"]) == 6
