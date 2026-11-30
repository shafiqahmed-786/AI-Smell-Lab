"""One metric, one value: committed docs must equal a fresh render from artifacts/."""
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pytest

from smell_lab import config as C

needs_artifacts = pytest.mark.skipif(not (C.MOL_ARTIFACTS / "summary.json").exists(), reason="artifacts not generated")
DOCS = ["EVALUATION_REPORT.md", "MODEL_CARD.md", "DATASET.md", "EXPERIMENTS.md", "ARCHITECTURE.md", "LIMITATIONS.md",
        "HARDWARE_GUIDE.md", "ENGINEERING_DECISIONS.md", "PORTFOLIO_PACK.md", "TECHNICAL_AUDIT.md", "README_2_0.md", "VERIFICATION_2_1.md"]


def _generator():
    spec = importlib.util.spec_from_file_location("make_reports", ROOT / "scripts" / "make_reports.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@needs_artifacts
def test_committed_docs_match_fresh_render_from_artifacts():
    gen = _generator()
    with tempfile.TemporaryDirectory() as td:
        assert gen.main(["--out", td]) == 0
        for name in DOCS:
            assert (Path(td) / "docs" / name).read_text() == (ROOT / "docs" / name).read_text(), f"{name} is stale: run python scripts/make_reports.py"
        assert (Path(td) / "README.md").read_text() == (ROOT / "README.md").read_text(), "README.md is stale"


@needs_artifacts
def test_no_unfilled_placeholders_in_docs():
    for f in [ROOT / "README.md"] + [ROOT / "docs" / n for n in DOCS]:
        assert not re.search(r"\{\{\w+\}\}", f.read_text()), f


@needs_artifacts
def test_headline_metric_has_one_value_everywhere():
    s = json.loads((C.MOL_ARTIFACTS / "summary.json").read_text())
    meta = json.loads((C.SMELL_MODEL_DIR / "metadata.json").read_text())
    auc = f"{meta['test_metrics_scaffold']['roc_auc_macro']:.4f}"
    for f in (ROOT / "README.md", ROOT / "docs" / "EVALUATION_REPORT.md", ROOT / "docs" / "LIMITATIONS.md"):
        assert auc in f.read_text(), f"{f.name} missing {auc}"
    sel = s["selected"]
    row = next(r for r in json.loads((C.MOL_ARTIFACTS / "results.json").read_text())
               if (r["split"], r["feature_set"], r["model"]) == ("scaffold", sel["feature_set"], sel["model"]))
    assert abs(row["test"]["roc_auc_macro"] - meta["test_metrics_scaffold"]["roc_auc_macro"]) < 1e-12   # grid result == shipped bundle


def test_no_absolute_sandbox_paths_in_source_or_docs():
    bad = []
    for p in list((ROOT / "smell_lab").rglob("*.py")) + list((ROOT / "docs").glob("*.md")) + [ROOT / "README.md"]:
        if "/home/claude" in p.read_text():
            bad.append(p.name)
    assert not bad, bad
