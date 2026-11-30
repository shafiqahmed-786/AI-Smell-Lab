import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import pytest

from smell_lab.chem.descriptors import functional_groups
from smell_lab.chem.minimol import (SmilesError, circular_fingerprint, graph_hash, is_valid_smiles, parse_smiles,
                                    scaffold_key)

KNOWN = {  # formula, average molecular weight (standard reference values)
    "CCO": ("C2H6O", 46.069), "COc1cc(C=O)ccc1O": ("C8H8O3", 152.149), "c1ccccc1": ("C6H6", 78.114),
    "CC1=CCC(CC1)C(C)=C": ("C10H16", 136.238), "CC(C)C1CCC(C)CC1O": ("C10H20O", 156.269),
    "Oc1ccccc1": ("C6H6O", 94.113), "O=Cc1ccco1": ("C5H4O2", 96.085), "CC(C)CCOC(C)=O": ("C7H14O2", 130.187),
    "Cn1cnc2c1c(=O)n(C)c(=O)n2C": ("C8H10N4O2", 194.194), "c1ccc2ccccc2c1": ("C10H8", 128.174),
    "c1cc[nH]c1": ("C4H5N", 67.091), "SCc1ccco1": ("C5H6OS", 114.17), "CC(=O)O": ("C2H4O2", 60.052),
    "Cc1cnc(C)cn1": ("C6H8N2", 108.144),
}


@pytest.mark.parametrize("smiles", list(KNOWN))
def test_formula_and_molecular_weight(smiles):
    m = parse_smiles(smiles)
    f, mw = KNOWN[smiles]
    assert m.formula() == f
    assert abs(m.mol_weight() - mw) < 0.03


def test_salt_formula_with_charges():
    assert parse_smiles("[Na+].[Cl-]").formula() == "ClNa"
    assert parse_smiles("[NH4+]").formula() == "H4N+"


@pytest.mark.parametrize("bad", ["", "   ", "C1CC", "c", "C(C", "CC)", "C=", "[Xx]", "xyz", "CCCCCC(C)(C)(C)C", "C1CC1C1"])
def test_invalid_smiles_rejected(bad):
    assert not is_valid_smiles(bad)
    with pytest.raises(SmilesError):
        parse_smiles(bad)


def test_non_string_input_is_invalid():
    assert not is_valid_smiles(None)  # type: ignore[arg-type]


def test_ring_counts():
    assert parse_smiles("c1ccc2ccccc2c1").n_aromatic_rings() == 2
    assert parse_smiles("C1CCCCC1").n_rings() == 1 and parse_smiles("C1CCCCC1").n_aromatic_rings() == 0
    assert parse_smiles("CCO").n_rings() == 0


def test_fingerprint_is_deterministic_and_has_bit_info():
    m = parse_smiles("COc1cc(C=O)ccc1O")
    b1, info1 = circular_fingerprint(m)
    b2, info2 = circular_fingerprint(parse_smiles("COc1cc(C=O)ccc1O"))
    assert (b1 == b2).all() and info1 == info2
    assert b1.shape == (2048,) and b1.dtype == np.uint8 and 10 < int(b1.sum()) < 80
    assert set(np.where(b1)[0]) == set(info1)


def test_fingerprint_invariant_to_atom_order():
    a = circular_fingerprint(parse_smiles("OCC"))[0]
    b = circular_fingerprint(parse_smiles("CCO"))[0]
    assert (a == b).all()
    assert graph_hash(parse_smiles("OCC")) == graph_hash(parse_smiles("CCO"))


def test_scaffold_keys_group_expected_molecules():
    k_benzene = scaffold_key(parse_smiles("c1ccccc1"))
    assert scaffold_key(parse_smiles("Cc1ccccc1")) == k_benzene           # side chain removed
    assert scaffold_key(parse_smiles("CCCc1ccccc1O")) == k_benzene
    assert scaffold_key(parse_smiles("c1ccc2ccccc2c1")) != k_benzene
    assert scaffold_key(parse_smiles("c1ccccc1CCc1ccccc1")) != k_benzene  # linker kept


def test_acyclic_handling_modes():
    sig_a = scaffold_key(parse_smiles("CCCCCC(=O)OCC"))
    sig_b = scaffold_key(parse_smiles("CCCCCCC(=O)OCC"))
    assert sig_a.startswith("ACYC") and sig_a == sig_b                    # same functional chemotype
    assert scaffold_key(parse_smiles("CCO")) != sig_a
    s1 = scaffold_key(parse_smiles("CCCCCC(=O)OCC"), acyclic_mode="singleton")
    s2 = scaffold_key(parse_smiles("CCCCCCC(=O)OCC"), acyclic_mode="singleton")
    assert s1.startswith("SINGLE") and s1 != s2


def test_exocyclic_double_bond_is_kept_in_scaffold():
    assert scaffold_key(parse_smiles("O=C1CCCCC1")) != scaffold_key(parse_smiles("C1CCCCC1"))


@pytest.mark.parametrize("smiles,group", [("CC(=O)OCC", "fg_ester"), ("CC(=O)O", "fg_carboxylic_acid"), ("CC=O", "fg_aldehyde"),
                                          ("CC(C)=O", "fg_ketone"), ("CCO", "fg_alcohol"), ("Oc1ccccc1", "fg_phenol"),
                                          ("COC", "fg_ether"), ("CCS", "fg_thiol"), ("CSC", "fg_thioether"), ("CCN", "fg_amine"),
                                          ("CC#N", "fg_nitrile"), ("CC(=O)N", "fg_amide"), ("ClCC", "fg_halide"),
                                          ("CC=CC", "fg_alkene"), ("O=Cc1ccco1", "fg_aromatic_O")])
def test_functional_groups(smiles, group):
    assert functional_groups(parse_smiles(smiles))[group] >= 1


def test_whole_dataset_parses():
    import pandas as pd

    csv = Path(__file__).resolve().parents[1] / "data" / "raw" / "curated_GS_LF_merged_4983.csv"
    smiles = pd.read_csv(csv)["nonStereoSMILES"].tolist()
    assert len(smiles) == 4983
    assert all(is_valid_smiles(s) for s in smiles)
