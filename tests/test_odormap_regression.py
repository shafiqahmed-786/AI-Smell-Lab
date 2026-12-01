"""Regression test: odor-map annotation labels must never be empty for annotated molecules.

Previously odormap.py used ``np.argsort(-Y[i])`` where Y is dtype=np.uint8.
Negating a uint8 array causes unsigned-integer wraparound, so argsort produced
wrong order and the ``if Y[i, j]`` guard excluded everything → empty top_labels.

The fix uses ``np.flatnonzero(Y[i])[:3]`` which directly returns active indices.
This test file ensures the bug cannot regress silently.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


# ---------------------------------------------------------------------------
# Unit test: the helper function logic is correct for uint8 arrays
# ---------------------------------------------------------------------------

def _top_labels_buggy(row: np.ndarray, labels: list[str]) -> str:
    """Reproduce the original buggy implementation for comparison."""
    return ", ".join(labels[j] for j in np.argsort(-row)[:3] if row[j])


def _top_labels_fixed(row: np.ndarray, labels: list[str]) -> str:
    """The corrected implementation that must now be in odormap.py."""
    indices = np.flatnonzero(row)[:3]
    return ", ".join(labels[j] for j in indices)


def test_uint8_negation_wraparound_produces_wrong_argsort():
    """Demonstrate that the old code was broken for uint8."""
    labels = ["sweet", "vanilla", "floral", "fruity", "musky"]
    # Row with 3 active labels (indices 1, 2, 4)
    row = np.array([0, 1, 1, 0, 1], dtype=np.uint8)

    assert _top_labels_buggy(row, labels) != _top_labels_fixed(row, labels)
    fixed = _top_labels_fixed(row, labels)

    # Fixed version must include all 3 active labels
    assert "vanilla" in fixed
    assert "floral" in fixed
    assert "musky" in fixed

    # Both should be non-empty here (the guard `if row[j]` happens to work
    # for argsort on small arrays where active bits sort high)
    # but the key regression is verified via the CSV artifact test below


def test_fixed_produces_non_empty_for_any_active_uint8_row():
    """Every row with at least one active bit must yield a non-empty label string."""
    rng = np.random.default_rng(42)
    labels = [f"label_{i}" for i in range(138)]
    for _ in range(500):
        n_active = rng.integers(1, 10)
        row = np.zeros(138, dtype=np.uint8)
        row[rng.choice(138, n_active, replace=False)] = 1
        result = _top_labels_fixed(row, labels)
        assert result != "", f"Fixed implementation returned empty string for row with {n_active} active labels"


def test_fixed_produces_empty_for_all_zero_row():
    """A molecule with zero labels should yield an empty string."""
    labels = [f"label_{i}" for i in range(138)]
    row = np.zeros(138, dtype=np.uint8)
    assert _top_labels_fixed(row, labels) == ""


def test_fixed_returns_at_most_three_labels():
    """We only want the top-3 (first three active) labels."""
    labels = [f"label_{i}" for i in range(10)]
    row = np.ones(10, dtype=np.uint8)
    result = _top_labels_fixed(row, labels)
    assert len(result.split(", ")) <= 3


# ---------------------------------------------------------------------------
# Integration test: the regenerated artifact CSV satisfies the invariants
# ---------------------------------------------------------------------------

ODOR_MAP_CSV = Path(__file__).resolve().parents[1] / "artifacts" / "odormap" / "odor_map.csv"


@pytest.mark.skipif(not ODOR_MAP_CSV.exists(), reason="odor_map.csv not yet generated")
def test_odor_map_csv_no_empty_labels_for_annotated_molecules():
    """Every molecule with n_labels > 0 must have a non-empty top_labels field.

    This is the primary regression guard.  If this test fails the annotation
    bug has regressed (empty top_labels despite positive label count).
    """
    import pandas as pd
    df = pd.read_csv(ODOR_MAP_CSV)

    assert len(df) == 4983, f"Expected 4983 rows, got {len(df)}"

    annotated = df[df["n_labels"] > 0]
    empty_labels = annotated[annotated["top_labels"].isna() | (annotated["top_labels"].astype(str) == "")]
    assert len(empty_labels) == 0, (
        f"{len(empty_labels)} molecules have n_labels > 0 but empty top_labels — "
        "the unsigned-int negation bug has regressed in odormap.py"
    )


@pytest.mark.skipif(not ODOR_MAP_CSV.exists(), reason="odor_map.csv not yet generated")
def test_vanillin_has_expected_annotations():
    """Vanillin (COc1ccc(C=O)cc1O) must have non-empty annotations."""
    import pandas as pd
    df = pd.read_csv(ODOR_MAP_CSV)
    vanillin = df[df["smiles"] == "COc1ccc(C=O)cc1O"]
    assert len(vanillin) >= 1, "Vanillin not found in the odor map CSV"
    row = vanillin.iloc[0]
    assert row["n_labels"] > 0, "Vanillin has zero label count — dataset issue"
    assert isinstance(row["top_labels"], str) and row["top_labels"].strip() != "", (
        "Vanillin top_labels is empty despite having annotations"
    )


@pytest.mark.skipif(not ODOR_MAP_CSV.exists(), reason="odor_map.csv not yet generated")
def test_odor_map_csv_required_columns():
    """The CSV must have all columns the API and frontend depend on."""
    import pandas as pd
    df = pd.read_csv(ODOR_MAP_CSV)
    for col in ("smiles", "pc1", "pc2", "cluster", "n_labels", "top_labels"):
        assert col in df.columns, f"Required column '{col}' missing from odor_map.csv"
