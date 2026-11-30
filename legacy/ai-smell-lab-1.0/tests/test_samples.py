import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import SAMPLE_LABELS, SAMPLES_JSON
from smell_model import validate_smiles


def test_six_samples_valid():
    samples = json.loads(SAMPLES_JSON.read_text())["samples"]
    assert [s["name"] for s in samples] == SAMPLE_LABELS
    for s in samples:
        assert s["description"] and s["emoji"]
        assert s["molecules"]
        assert abs(sum(m["weight"] for m in s["molecules"]) - 1.0) < 0.01
        for m in s["molecules"]:
            assert m["name"] and m["smiles"] and m["weight"] > 0
            assert validate_smiles(m["smiles"])[0], f"Invalid SMILES in {s['name']}: {m}"
