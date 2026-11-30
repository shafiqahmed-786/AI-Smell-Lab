"""Command line interface:  python -m smell_lab.cli <command> [options]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from smell_lab import config as C
from smell_lab.logging_utils import setup_logging


def _cmd_train_molecular(a) -> int:
    from smell_lab.molecular.train import run_experiments
    s = run_experiments(seed=a.seed, B=a.bootstrap)
    print(json.dumps({"selected": s["selected"], "bundle": s["bundle"]}, indent=2))
    return 0


def _cmd_train_enose(a) -> int:
    from smell_lab.enose.pipeline import run_enose_experiments
    s = run_enose_experiments(seed=a.seed)
    print(json.dumps({"selected": s["selected"], "bundle": s["bundle"]}, indent=2))
    return 0


def _cmd_predict(a) -> int:
    from smell_lab.molecular.predict import SmellPredictor
    p = SmellPredictor.load()
    res = p.predict(a.smiles)
    if not res.valid:
        print(f"invalid SMILES: {res.error}", file=sys.stderr)
        return 2
    print(json.dumps({"smiles": a.smiles, "formula": res.formula, "mol_weight": round(res.mol_weight, 3), "value_kind": p.value_kind,
                      "top": res.top(p.labels, a.top)}, indent=2))
    return 0


def _cmd_similar(a) -> int:
    from smell_lab.molecular.similarity import CAVEAT, SimilarityIndex
    out = SimilarityIndex.from_dataset().search(a.smiles, k=a.k)
    print(json.dumps({"results": out, "caveat": CAVEAT}, indent=2))
    return 0


def _cmd_batch(a) -> int:
    from smell_lab.molecular.batch import analyze, read_smiles_csv
    from smell_lab.molecular.predict import SmellPredictor
    df, col = read_smiles_csv(Path(a.input).read_bytes(), a.column)
    out, summary = analyze(df, col, SmellPredictor.load(), a.top, a.all_labels)
    out.to_csv(a.output, index=False)
    Path(a.output).with_suffix(".summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({k: summary[k] for k in ("n_rows", "n_valid", "n_invalid")}))
    return 0


def _cmd_build_explainer(a) -> int:
    from smell_lab.molecular.explain import build_surrogate
    from smell_lab.molecular.predict import SmellPredictor
    print(json.dumps(build_surrogate(SmellPredictor.load()), indent=2))
    return 0


def _cmd_odor_map(a) -> int:
    from smell_lab.molecular.odormap import build_odor_map
    s = build_odor_map()
    print(json.dumps({k: s[k] for k in s if k.startswith("spearman") or k.startswith("explained")}, indent=2))
    return 0


def _cmd_ports(a) -> int:
    try:
        import serial.tools.list_ports  # type: ignore
    except ImportError:
        print("pyserial not installed: pip install pyserial", file=sys.stderr)
        return 3
    for p in serial.tools.list_ports.comports():
        print(p.device, p.description)
    return 0


def _cmd_record(a) -> int:
    from smell_lab.hardware.recorder import HardwareUnavailable, SessionMeta, SerialSource, SimulatedDevice, record_session
    meta = SessionMeta(sample_id=a.sample_id, label=a.label, notes=a.notes, mode="simulated_device" if a.simulate else "hardware")
    try:
        src = SimulatedDevice(a.cycles, seed=a.seed) if a.simulate else SerialSource(a.port)
        summary = record_session(src, meta, Path(a.out), a.cycles)
    except HardwareUnavailable as e:
        print(f"hardware unavailable: {e}\nUse --simulate for a dry run.", file=sys.stderr)
        return 3
    print(json.dumps({k: summary[k] for k in ("csv", "counters", "complete", "mode")}, indent=2))
    return 0


def _cmd_hardware_status(a) -> int:
    from smell_lab.hardware.readiness import dataset_report, real_classification_enabled
    ok, reasons = real_classification_enabled(Path(a.recordings), Path(a.evaluation) if a.evaluation else None)
    print(json.dumps({"real_classification_enabled": ok, "blocking_reasons": reasons, "dataset": dataset_report(Path(a.recordings))}, indent=2))
    return 0


def _cmd_verify(a) -> int:
    from smell_lab.repro import sha256_file
    bad = []
    if sha256_file(C.RAW_CSV) != C.DATASET_SHA256:
        bad.append("dataset checksum mismatch")
    for p in (C.SMELL_MODEL_DIR / "bundle.joblib", C.NOSE_MODEL_DIR / "bundle.joblib"):
        if not p.exists():
            bad.append(f"missing {p.relative_to(C.PROJECT_ROOT)}")
    meta = C.SMELL_MODEL_DIR / "metadata.json"
    mf = C.MOL_ARTIFACTS / "summary.json"
    if mf.exists() and (C.SMELL_MODEL_DIR / "bundle.joblib").exists():
        want = json.loads(mf.read_text())["bundle"]["sha256"]
        if sha256_file(C.SMELL_MODEL_DIR / "bundle.joblib") != want:
            bad.append("molecular bundle checksum differs from manifest")
    print(json.dumps({"ok": not bad, "problems": bad}, indent=2))
    return 0 if not bad else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="smell_lab", description=__doc__)
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("train-molecular"); s.add_argument("--seed", type=int, default=C.RANDOM_SEED); s.add_argument("--bootstrap", type=int, default=200); s.set_defaults(f=_cmd_train_molecular)
    s = sub.add_parser("train-enose"); s.add_argument("--seed", type=int, default=C.RANDOM_SEED); s.set_defaults(f=_cmd_train_enose)
    s = sub.add_parser("predict"); s.add_argument("smiles"); s.add_argument("--top", type=int, default=8); s.set_defaults(f=_cmd_predict)
    s = sub.add_parser("similar"); s.add_argument("smiles"); s.add_argument("-k", type=int, default=5); s.set_defaults(f=_cmd_similar)
    s = sub.add_parser("batch"); s.add_argument("input"); s.add_argument("output"); s.add_argument("--column"); s.add_argument("--top", type=int, default=5); s.add_argument("--all-labels", action="store_true"); s.set_defaults(f=_cmd_batch)
    s = sub.add_parser("build-explainer"); s.set_defaults(f=_cmd_build_explainer)
    s = sub.add_parser("odor-map"); s.set_defaults(f=_cmd_odor_map)
    s = sub.add_parser("ports"); s.set_defaults(f=_cmd_ports)
    s = sub.add_parser("record"); s.add_argument("--port"); s.add_argument("--sample-id", required=True); s.add_argument("--label", required=True)
    s.add_argument("--cycles", type=int, default=60); s.add_argument("--out", default="recordings"); s.add_argument("--notes", default="")
    s.add_argument("--simulate", action="store_true", help="use the simulated device (dry run; never counts as real data)"); s.add_argument("--seed", type=int, default=0); s.set_defaults(f=_cmd_record)
    s = sub.add_parser("hardware-status"); s.add_argument("--recordings", default="recordings"); s.add_argument("--evaluation"); s.set_defaults(f=_cmd_hardware_status)
    s = sub.add_parser("verify"); s.set_defaults(f=_cmd_verify)
    a = ap.parse_args(argv)
    setup_logging(10 if a.verbose else 20)
    if a.cmd == "record" and not a.simulate and not a.port:
        ap.error("--port is required unless --simulate is given")
    return int(a.f(a))


if __name__ == "__main__":
    raise SystemExit(main())
