"""Graph-derived descriptors for the built-in back-end (no RDKit).

Names ending in ``_approx`` are simple graph approximations of the RDKit/Lipinski
quantities of the same name; they are NOT numerically identical to RDKit.
Crippen logP and Ertl TPSA are deliberately NOT reproduced (they need full atom-type
tables); the RDKit back-end provides them when installed.
"""
from __future__ import annotations

import numpy as np

from .minimol import HALOGENS, Mol

CORE_NAMES = ["mol_wt", "n_heavy", "n_hetero", "n_rotatable_approx", "n_aromatic_rings",
              "n_rings", "hbd_approx", "hba_approx"]
EXTRA_NAMES = ["fsp3", "carbon_fraction", "n_double_bonds", "n_triple_bonds", "n_halogen",
               "n_N", "n_O", "n_S", "formal_charge_abs", "n_components"]
FG_NAMES = ["fg_aldehyde", "fg_ketone", "fg_carboxylic_acid", "fg_ester", "fg_amide",
            "fg_alcohol", "fg_phenol", "fg_ether", "fg_thiol", "fg_thioether", "fg_amine",
            "fg_nitrile", "fg_halide", "fg_alkene", "fg_aromatic_O", "fg_aromatic_S",
            "fg_aromatic_N"]
EXT_NAMES = CORE_NAMES + EXTRA_NAMES + FG_NAMES


def _carbonyl_o(m: Mol, c: int) -> int | None:
    for j, o in m.nbrs[c]:
        if o == 2.0 and m.atoms[j].symbol == "O" and len(m.nbrs[j]) == 1:
            return j
    return None


def functional_groups(m: Mol) -> dict[str, int]:
    fg = dict.fromkeys(FG_NAMES, 0)
    A = m.atoms
    for i, a in enumerate(A):
        sym, nb = a.symbol, m.nbrs[i]
        if sym == "C" and not a.aromatic:
            co = _carbonyl_o(m, i)
            if co is not None:
                others = [j for j, _ in nb if j != co]
                if m.hcount[i] >= 1 and len(others) <= 1:
                    fg["fg_aldehyde"] += 1
                elif any(A[j].symbol == "N" for j in others):
                    fg["fg_amide"] += 1
                else:
                    oo = [j for j in others if A[j].symbol == "O"]
                    if oo:
                        j = oo[0]
                        if m.hcount[j] > 0 or A[j].charge == -1:
                            fg["fg_carboxylic_acid"] += 1
                        else:
                            fg["fg_ester"] += 1
                    elif others and all(A[j].symbol == "C" for j in others):
                        fg["fg_ketone"] += 1
            if any(o == 3.0 and A[j].symbol == "N" for j, o in nb):
                fg["fg_nitrile"] += 1
            fg["fg_alkene"] += sum(1 for j, o in nb if o == 2.0 and j > i and A[j].symbol == "C"
                                   and not A[j].aromatic)
        elif sym == "O" and not a.aromatic:
            heavy = [j for j, _ in nb]
            carb = [j for j in heavy if A[j].symbol == "C" and _carbonyl_o(m, j) is not None]
            if len(heavy) == 1 and m.hcount[i] > 0 and not carb and A[heavy[0]].symbol == "C":
                fg["fg_phenol" if A[heavy[0]].aromatic else "fg_alcohol"] += 1
            elif len(heavy) == 2 and all(A[j].symbol == "C" for j in heavy) and not carb:
                fg["fg_ether"] += 1
        elif sym == "S" and not a.aromatic:
            heavy = [j for j, _ in nb]
            if len(heavy) == 1 and m.hcount[i] > 0:
                fg["fg_thiol"] += 1
            elif len(heavy) == 2 and all(A[j].symbol in ("C", "S") for j in heavy):
                fg["fg_thioether"] += 1
        elif sym == "N" and not a.aromatic and a.charge == 0:
            heavy = [j for j, _ in nb]
            if heavy and all(o == 1.0 for _, o in nb) and not any(
                    A[j].symbol == "C" and _carbonyl_o(m, j) is not None for j in heavy):
                fg["fg_amine"] += 1
        if sym in HALOGENS and any(A[j].symbol == "C" for j, _ in nb):
            fg["fg_halide"] += 1
        if a.aromatic:
            key = {"O": "fg_aromatic_O", "S": "fg_aromatic_S", "N": "fg_aromatic_N"}.get(sym)
            if key:
                fg[key] += 1
    return fg


def extended_descriptors(m: Mol) -> dict[str, float]:
    c = m.formula_counts()
    heavy = max(m.n_heavy, 1)
    A = m.atoms
    n_c = c.get("C", 0)
    hetero = sum(v for k, v in c.items() if k not in ("C", "H"))
    rot = 0
    for (i, j), o in m.bonds.items():
        if o == 1.0 and (i, j) not in m.ring_bonds and len(m.nbrs[i]) > 1 and len(m.nbrs[j]) > 1:
            rot += 1
    sp3 = sum(1 for i, a in enumerate(A) if a.symbol == "C" and not a.aromatic and all(o == 1.0 for _, o in m.nbrs[i]))
    d: dict[str, float] = {
        "mol_wt": m.mol_weight(), "n_heavy": float(m.n_heavy), "n_hetero": float(hetero),
        "n_rotatable_approx": float(rot), "n_aromatic_rings": float(m.n_aromatic_rings()),
        "n_rings": float(m.n_rings()),
        "hbd_approx": float(sum(1 for i, a in enumerate(A) if a.symbol in ("N", "O") and m.hcount[i] > 0)),
        "hba_approx": float(c.get("N", 0) + c.get("O", 0)),
        "fsp3": sp3 / n_c if n_c else 0.0, "carbon_fraction": n_c / heavy,
        "n_double_bonds": float(sum(1 for o in m.bonds.values() if o == 2.0)),
        "n_triple_bonds": float(sum(1 for o in m.bonds.values() if o == 3.0)),
        "n_halogen": float(sum(v for k, v in c.items() if k in HALOGENS)),
        "n_N": float(c.get("N", 0)), "n_O": float(c.get("O", 0)), "n_S": float(c.get("S", 0)),
        "formal_charge_abs": float(sum(abs(a.charge) for a in A)),
        "n_components": float(len(m.components())),
    }
    d.update({k: float(v) for k, v in functional_groups(m).items()})
    return d


def descriptor_vector(m: Mol) -> np.ndarray:
    d = extended_descriptors(m)
    return np.array([d[k] for k in EXT_NAMES], dtype=np.float32)
