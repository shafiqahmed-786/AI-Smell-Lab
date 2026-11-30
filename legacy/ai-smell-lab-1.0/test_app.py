"""test_app.py — runnable as `python test_app.py` without opening Streamlit.
Covers molecule model, e-nose, classifier, samples, and integration.
Exits non-zero on any failure.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

PASS = FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS {name}")
    else:
        FAIL += 1
        print(f"  FAIL {name} {detail}")


def main() -> int:
    print("== AI Smell Lab — test_app.py ==")
    from config import SAMPLE_LABELS
    from sensor import readings_to_vector, simulate_sniff
    from smell_model import (
        calculate_molecular_features,
        get_top_descriptors,
        load_smell_model,
        predict_molecule_smell,
        predict_sample_smell,
        validate_smiles,
    )

    samples = json.loads(Path("samples.json").read_text())["samples"]

    print("-- molecule model --")
    check("valid SMILES vanillin", validate_smiles("COc1cc(C=O)ccc1O")[0])
    check("invalid SMILES rejected", not validate_smiles("not_a_smiles")[0])
    check("empty SMILES rejected", not validate_smiles("")[0])
    feats = calculate_molecular_features("COc1cc(C=O)ccc1O")
    check("features have MolWt ~152", abs(feats["molecular_weight"] - 152.15) < 1.0, str(feats["molecular_weight"]))
    check("features have formula", feats["formula"] == "C8H8O3", feats["formula"])
    model, labels = load_smell_model()
    check("model loads, 138 labels", len(labels) == 138, str(len(labels)))
    res = predict_molecule_smell("COc1cc(C=O)ccc1O")
    check("prediction has 138 outputs", len(res["predictions"]) == 138)
    check("top-5 ranked", len(res["top_descriptors"]) == 5 and res["top_descriptors"][0]["score"] >= res["top_descriptors"][-1]["score"])
    check("unseen molecule works", len(predict_molecule_smell("CCO")["predictions"]) == 138)  # ethanol, unseen-ish
    check("get_top_descriptors", len(get_top_descriptors(res["predictions"], top_k=3)) == 3)
    check("invalid SMILES raises", _raises(lambda: predict_molecule_smell("!!!")))

    print("-- electronic nose --")
    mols = samples[0]["molecules"]
    r1 = simulate_sniff(mols, seed=42)
    r2 = simulate_sniff(mols, seed=42)
    r3 = simulate_sniff(mols, seed=7)
    check("exactly 8 channels + humidity", len([k for k in r1 if k.startswith("sensor_")]) == 8 and "humidity" in r1)
    check("numeric readings in [0,1]", all(isinstance(v, float) and 0.0 <= v <= 1.0 for k, v in r1.items() if k.startswith("sensor_")))
    check("humidity in 30..70", 30.0 <= r1["humidity"] <= 70.0)
    check("seed reproducible", r1 == r2)
    check("different seed differs", r1 != r3)
    check("vector length 8", len(readings_to_vector(r1)) == 8)

    print("-- classifier --")
    import joblib

    from config import NOSE_METADATA, NOSE_MODEL

    check("nose model file exists", NOSE_MODEL.exists())
    clf = joblib.load(NOSE_MODEL)
    check("nose predicts 1 of 6 labels", clf.predict(readings_to_vector(r1).reshape(1, -1))[0] in SAMPLE_LABELS)
    meta = json.loads(NOSE_METADATA.read_text())
    check("nose metadata has accuracy", 0.0 <= meta["accuracy"] <= 1.0, str(meta.get("accuracy")))
    check("nose metadata labels = 6", meta["labels"] == SAMPLE_LABELS)

    print("-- samples --")
    check("6 samples", len(samples) == 6)
    check("sample names match", [s["name"] for s in samples] == SAMPLE_LABELS)
    for s in samples:
        ok = all(validate_smiles(m["smiles"])[0] for m in s["molecules"])
        wsum = sum(m["weight"] for m in s["molecules"])
        check(f"sample {s['name']}: valid SMILES, weights sum ~1 ({wsum:.2f})", ok and abs(wsum - 1.0) < 0.01)

    print("-- integration --")
    for s in samples:
        reading = simulate_sniff(s["molecules"], seed=123)
        pred = clf.predict(readings_to_vector(reading).reshape(1, -1))[0]
        agg = predict_sample_smell(s["molecules"])
        check(f"sniff {s['name']}: nose={pred}, top descriptor present",
              pred in SAMPLE_LABELS and len(agg["top_descriptors"]) == 5)
        json.dumps({"reading": reading, "pred": str(pred), "agg": agg["top_descriptors"]})  # JSON-serializable
    check("integration outputs JSON-serializable", True)

    print(f"\nResult: {PASS} passed, {FAIL} failed")
    return 1 if FAIL else 0


def _raises(fn) -> bool:
    try:
        fn()
    except Exception:
        return True
    return False


if __name__ == "__main__":
    raise SystemExit(main())
