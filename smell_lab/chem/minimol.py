"""Built-in minimal SMILES graph toolkit (pure Python, no RDKit).

Purpose
-------
AI Smell Lab 2.0 has two chemistry back-ends behind one featurizer contract:

* ``builtin``  - this module.  Always available, deterministic, CPU-only.
* ``rdkit``    - optional (``smell_lab.chem.rdkit_backend``), richer descriptors.

The built-in back-end is NOT RDKit.  Its circular fingerprint is ECFP-style
(radius 2, folded to 2048 bits) but is **not bit-compatible** with RDKit's Morgan
fingerprint; its Murcko-style scaffold keys are Weisfeiler-Lehman graph hashes,
not RDKit canonical scaffold SMILES.  Every trained model records which
back-end produced its features, and the two are never silently mixed.

Scope: organic-subset atoms, bracket atoms (charges, explicit H, isotopes),
aromatic lower-case atoms, branches, ring closures, disconnected components.
Stereo marks are parsed and ignored.  Unsupported syntax raises ``SmilesError``.
"""
from __future__ import annotations

import hashlib
import re
import struct
import zlib
from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np

# Average atomic masses (conventional values, as used by most toolkits).
ATOMIC_MASS: dict[str, float] = {
    "H": 1.008, "He": 4.0026, "B": 10.81, "C": 12.011, "N": 14.007, "O": 15.999,
    "F": 18.998, "Na": 22.990, "Mg": 24.305, "Al": 26.982, "Si": 28.086,
    "P": 30.974, "S": 32.065, "Cl": 35.453, "K": 39.098, "Ca": 40.078,
    "Ti": 47.867, "V": 50.942, "Cr": 51.996, "Fe": 55.845, "Co": 58.933,
    "Cu": 63.546, "Zn": 65.38, "Br": 79.904, "I": 126.904, "Bi": 208.980,
    "Se": 78.971, "As": 74.922,
}
ATOMIC_NUM: dict[str, int] = {
    "H": 1, "He": 2, "B": 5, "C": 6, "N": 7, "O": 8, "F": 9, "Na": 11, "Mg": 12,
    "Al": 13, "Si": 14, "P": 15, "S": 16, "Cl": 17, "K": 19, "Ca": 20, "Ti": 22,
    "V": 23, "Cr": 24, "Fe": 26, "Co": 27, "Cu": 29, "Zn": 30, "Br": 35, "I": 53,
    "Bi": 83, "Se": 34, "As": 33,
}
_VALENCES: dict[str, tuple[int, ...]] = {
    "B": (3,), "C": (4,), "N": (3, 5), "O": (2,), "P": (3, 5), "S": (2, 4, 6),
    "F": (1,), "Cl": (1,), "Br": (1,), "I": (1,),
}
_ORGANIC = ("Cl", "Br", "B", "C", "N", "O", "P", "S", "F", "I", "b", "c", "n", "o", "s", "p")
_BRACKET = re.compile(
    r"\[(?P<iso>\d+)?(?P<sym>[A-Z][a-z]?|se|as|[cnops])(?P<chi>@{1,2})?"
    r"(?P<h>H\d*)?(?P<chg>\+\d+|-\d+|\++|-+)?(?::(?P<cls>\d+))?\]"
)
_BOND_ORDER = {"-": 1.0, "=": 2.0, "#": 3.0, ":": 1.5, "/": 1.0, "\\": 1.0}
HALOGENS = frozenset({"F", "Cl", "Br", "I"})


class SmilesError(ValueError):
    """Raised for syntactically or chemically invalid / unsupported SMILES."""


@dataclass
class Atom:
    idx: int
    symbol: str
    aromatic: bool = False
    charge: int = 0
    isotope: int = 0
    explicit_h: int | None = None  # only set for bracket atoms
    bracket: bool = False


class Mol:
    """Heavy-atom graph with implicit hydrogens resolved."""

    def __init__(self, atoms: list[Atom], bonds: dict[tuple[int, int], float], smiles: str):
        self.smiles = smiles
        self.atoms = atoms
        self.bonds = bonds
        self.nbrs: list[list[tuple[int, float]]] = [[] for _ in atoms]
        for (i, j), order in bonds.items():
            self.nbrs[i].append((j, order))
            self.nbrs[j].append((i, order))
        self.hcount = [self._total_h(a) for a in atoms]
        self._check_valence()
        self.ring_bonds = self._ring_bonds()
        self.ring_atoms = {i for b in self.ring_bonds for i in b}
        for a in atoms:
            if a.aromatic and a.idx not in self.ring_atoms:
                raise SmilesError(f"aromatic atom {a.idx} ({a.symbol}) is not in a ring: {smiles!r}")

    # ------------------------------------------------------------------ hydrogens
    def _total_h(self, a: Atom) -> int:
        if a.bracket:
            return a.explicit_h or 0
        sym = a.symbol
        orders = [o for _, o in self.nbrs[a.idx]]
        vals = _VALENCES[sym]
        if a.aromatic:
            k = sum(1 for o in orders if o == 1.5)
            s = sum(o for o in orders if o != 1.5)
            valence = k + s
            if sym in ("C", "N", "P") and valence < vals[0]:
                valence += 1  # one pi bond in the Kekule form
        else:
            valence = sum(orders)
        for v in vals:
            if v >= valence:
                return int(round(v - valence))
        return 0

    def _check_valence(self) -> None:
        for a in self.atoms:
            if a.bracket or a.symbol not in _VALENCES:
                continue
            used = sum(1 if o == 1.5 else o for _, o in self.nbrs[a.idx])
            if used > max(_VALENCES[a.symbol]) + (1 if a.aromatic else 0):
                raise SmilesError(f"valence exceeded on {a.symbol} (atom {a.idx}): {self.smiles!r}")

    # ------------------------------------------------------------------ rings
    def _ring_bonds(self) -> set[tuple[int, int]]:
        """Non-bridge edges (Tarjan low-link, iterative)."""
        n = len(self.atoms)
        disc = [-1] * n
        low = [0] * n
        bridges: set[tuple[int, int]] = set()
        timer = 0
        for root in range(n):
            if disc[root] != -1:
                continue
            stack = [(root, -1, iter(self.nbrs[root]))]
            disc[root] = low[root] = timer
            timer += 1
            while stack:
                u, parent, it = stack[-1]
                advanced = False
                for v, _ in it:
                    if v == parent:
                        continue
                    if disc[v] == -1:
                        disc[v] = low[v] = timer
                        timer += 1
                        stack.append((v, u, iter(self.nbrs[v])))
                        advanced = True
                        break
                    low[u] = min(low[u], disc[v])
                if advanced:
                    continue
                stack.pop()
                if stack:
                    p = stack[-1][0]
                    low[p] = min(low[p], low[u])
                    if low[u] > disc[p]:
                        bridges.add((min(p, u), max(p, u)))
        return {b for b in self.bonds if b not in bridges}

    # ------------------------------------------------------------------ basics
    @property
    def n_heavy(self) -> int:
        return sum(1 for a in self.atoms if a.symbol != "H")

    def components(self) -> list[list[int]]:
        seen: set[int] = set()
        comps: list[list[int]] = []
        for s in range(len(self.atoms)):
            if s in seen:
                continue
            comp, dq = [], deque([s])
            seen.add(s)
            while dq:
                u = dq.popleft()
                comp.append(u)
                for v, _ in self.nbrs[u]:
                    if v not in seen:
                        seen.add(v)
                        dq.append(v)
            comps.append(sorted(comp))
        return comps

    def formula_counts(self) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for a, h in zip(self.atoms, self.hcount):
            counts[a.symbol] += 1
            if h:
                counts["H"] += h
        return dict(counts)

    def formula(self) -> str:
        c = self.formula_counts()
        keys = sorted(c)
        if "C" in c:
            order = ["C"] + (["H"] if "H" in c else []) + [k for k in keys if k not in ("C", "H")]
        else:
            order = keys
        s = "".join(f"{k}{c[k] if c[k] > 1 else ''}" for k in order)
        q = sum(a.charge for a in self.atoms)
        if q:
            s += ("+" if q > 0 else "-") + (str(abs(q)) if abs(q) > 1 else "")
        return s

    def mol_weight(self) -> float:
        return float(sum(ATOMIC_MASS[k] * v for k, v in self.formula_counts().items()))

    @staticmethod
    def _cyclomatic(bonds: list[tuple[int, int]]) -> int:
        if not bonds:
            return 0
        nodes = {i for b in bonds for i in b}
        parent = {i: i for i in nodes}

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i, j in bonds:
            parent[find(i)] = find(j)
        return len(bonds) - len(nodes) + len({find(i) for i in nodes})

    def n_aromatic_rings(self) -> int:
        """Cyclomatic number of the aromatic-bond subgraph (exact for fused benzenoids)."""
        return self._cyclomatic([b for b, o in self.bonds.items() if o == 1.5])

    def n_rings(self) -> int:
        return self._cyclomatic(list(self.ring_bonds))

    def atom_label(self, i: int) -> str:
        a = self.atoms[i]
        s = a.symbol + ("(arom)" if a.aromatic else "")
        if self.hcount[i]:
            s += f"H{self.hcount[i]}" if self.hcount[i] > 1 else "H"
        if a.charge:
            s += f"{'+' if a.charge > 0 else '-'}{abs(a.charge) if abs(a.charge) > 1 else ''}"
        return s


# ---------------------------------------------------------------------- parser
def parse_smiles(smiles: str) -> Mol:
    if not isinstance(smiles, str) or not smiles.strip():
        raise SmilesError("empty SMILES")
    smi = smiles.strip()
    atoms: list[Atom] = []
    bonds: dict[tuple[int, int], float] = {}
    stack: list[int] = []
    rings: dict[str, tuple[int, str | None]] = {}
    prev: int | None = None
    pending: str | None = None
    i = 0

    def add_bond(a: int, b: int, ch: str | None) -> None:
        if a == b:
            raise SmilesError(f"self-bond: {smi!r}")
        key = (min(a, b), max(a, b))
        if key in bonds:
            raise SmilesError(f"duplicate bond: {smi!r}")
        if ch is None:
            order = 1.5 if (atoms[a].aromatic and atoms[b].aromatic) else 1.0
        else:
            order = _BOND_ORDER[ch]
        bonds[key] = order

    while i < len(smi):
        c = smi[i]
        if c == "(":
            if prev is None:
                raise SmilesError(f"branch without atom: {smi!r}")
            stack.append(prev)
            i += 1
        elif c == ")":
            if not stack:
                raise SmilesError(f"unbalanced ')': {smi!r}")
            prev = stack.pop()
            i += 1
        elif c == ".":
            prev, pending = None, None
            i += 1
        elif c in _BOND_ORDER:
            pending = c
            i += 1
        elif c.isdigit() or c == "%":
            if c == "%":
                label, i = smi[i + 1:i + 3], i + 3
            else:
                label, i = c, i + 1
            if prev is None:
                raise SmilesError(f"ring closure without atom: {smi!r}")
            if label in rings:
                j, ch_open = rings.pop(label)
                add_bond(prev, j, pending or ch_open)
            else:
                rings[label] = (prev, pending)
            pending = None
        else:
            if c == "[":
                m = _BRACKET.match(smi, i)
                if not m:
                    raise SmilesError(f"unsupported bracket atom at {i}: {smi!r}")
                sym = m.group("sym")
                arom = sym[0].islower()
                sym = sym.capitalize() if arom else sym
                if sym not in ATOMIC_MASS:
                    raise SmilesError(f"unsupported element {sym!r}: {smi!r}")
                h = m.group("h")
                explicit_h = 0 if not h else (int(h[1:]) if len(h) > 1 else 1)
                chg = m.group("chg")
                charge = 0
                if chg:
                    sign = 1 if chg[0] == "+" else -1
                    charge = sign * (int(chg[1:]) if len(chg) > 1 and chg[1:].isdigit() else len(chg))
                atom = Atom(len(atoms), sym, arom, charge, int(m.group("iso") or 0), explicit_h, True)
                i = m.end()
            else:
                tok = next((t for t in _ORGANIC if smi.startswith(t, i)), None)
                if tok is None:
                    raise SmilesError(f"unexpected character {c!r} at {i}: {smi!r}")
                arom = tok[0].islower()
                atom = Atom(len(atoms), tok.upper() if arom else tok, arom)
                i += len(tok)
            atoms.append(atom)
            if prev is not None:
                add_bond(prev, atom.idx, pending)
            prev, pending = atom.idx, None
    if stack:
        raise SmilesError(f"unbalanced '(': {smi!r}")
    if rings:
        raise SmilesError(f"unclosed ring: {smi!r}")
    if pending:
        raise SmilesError(f"dangling bond: {smi!r}")
    if not atoms:
        raise SmilesError("no atoms")
    return Mol(atoms, bonds, smi)


def is_valid_smiles(smiles: str) -> bool:
    try:
        parse_smiles(smiles)
        return True
    except SmilesError:
        return False


# ---------------------------------------------------------------------- hashing
def _h(*ints: int) -> int:
    return zlib.crc32(struct.pack(f"<{len(ints)}q", *ints)) & 0xFFFFFFFF


def _bond_code(order: float) -> int:
    return {1.0: 1, 2.0: 2, 3.0: 3, 1.5: 4}[order]


def atom_invariant(mol: Mol, i: int) -> int:
    a = mol.atoms[i]
    return _h(ATOMIC_NUM[a.symbol], len(mol.nbrs[i]), mol.hcount[i], a.charge, a.isotope,
              int(i in mol.ring_atoms), int(a.aromatic))


def circular_fingerprint(mol: Mol, radius: int = 2, n_bits: int = 2048
                         ) -> tuple[np.ndarray, dict[int, list[tuple[int, int]]]]:
    """ECFP-style folded binary fingerprint plus bit_info {bit: [(center_atom, radius)]}.

    Follows the Morgan/ECFP scheme (iterative neighbourhood hashing, duplicate
    environments dropped) but is NOT bit-compatible with RDKit.
    """
    n = len(mol.atoms)
    ids = [atom_invariant(mol, i) for i in range(n)]
    dist = []
    for s in range(n):
        d = {s: 0}
        dq = deque([s])
        while dq:
            u = dq.popleft()
            for v, _ in mol.nbrs[u]:
                if v not in d:
                    d[v] = d[u] + 1
                    dq.append(v)
        dist.append(d)
    bits = np.zeros(n_bits, dtype=np.uint8)
    info: dict[int, list[tuple[int, int]]] = defaultdict(list)
    seen_env: set[frozenset] = set()
    for i in range(n):
        b = ids[i] % n_bits
        bits[b] = 1
        info[b].append((i, 0))
    for r in range(1, radius + 1):
        new_ids = []
        for i in range(n):
            env = sorted((_bond_code(o), ids[j]) for j, o in mol.nbrs[i])
            flat = [r, ids[i]] + [x for pair in env for x in pair]
            new_ids.append(_h(*flat))
        ids = new_ids
        for i in range(n):
            d = dist[i]
            env_bonds = frozenset(b for b in mol.bonds
                                  if min(d.get(b[0], 99), d.get(b[1], 99)) <= r - 1)
            if not env_bonds or env_bonds in seen_env:
                continue
            seen_env.add(env_bonds)
            b = ids[i] % n_bits
            bits[b] = 1
            info[b].append((i, r))
    return bits, dict(info)


def environment_atoms(mol: Mol, center: int, radius: int) -> list[int]:
    d = {center: 0}
    dq = deque([center])
    while dq:
        u = dq.popleft()
        for v, _ in mol.nbrs[u]:
            if v not in d and d[u] < radius:
                d[v] = d[u] + 1
                dq.append(v)
    return sorted(d)


def describe_environment(mol: Mol, center: int, radius: int) -> str:
    atoms = environment_atoms(mol, center, radius)
    nb = ", ".join(mol.atom_label(j) for j, _ in mol.nbrs[center])
    return f"{mol.atom_label(center)} [radius {radius}; {len(atoms)} atoms; neighbours: {nb or 'none'}]"


# ---------------------------------------------------------------------- scaffolds
def _wl_hash(mol: Mol, atom_ids: Iterable[int], iterations: int = 4) -> str:
    keep = sorted(set(atom_ids))
    if not keep:
        return ""
    ks = set(keep)
    lab = {i: _h(ATOMIC_NUM[mol.atoms[i].symbol], int(mol.atoms[i].aromatic), mol.atoms[i].charge)
           for i in keep}
    for _ in range(iterations):
        new = {}
        for i in keep:
            env = sorted((_bond_code(o), lab[j]) for j, o in mol.nbrs[i] if j in ks)
            new[i] = _h(lab[i], *[x for pair in env for x in pair])
        lab = new
    return hashlib.md5(",".join(str(x) for x in sorted(lab.values())).encode()).hexdigest()[:16]


def murcko_atoms(mol: Mol) -> set[int]:
    """Murcko-style framework atoms: rings + linkers, plus exocyclic double-bonded atoms."""
    alive = set(range(len(mol.atoms)))
    changed = True
    while changed:
        changed = False
        for i in list(alive):
            if sum(1 for j, _ in mol.nbrs[i] if j in alive) <= 1:
                alive.discard(i)
                changed = True
    keep = set(alive)
    for i in list(alive):
        for j, o in mol.nbrs[i]:
            if j not in alive and o == 2.0 and len(mol.nbrs[j]) == 1:
                keep.add(j)
    return keep if alive else set()


def acyclic_signature(mol: Mol) -> str:
    c = mol.formula_counts()
    n_co = sum(1 for (i, j), o in mol.bonds.items() if o == 2.0 and
               {mol.atoms[i].symbol, mol.atoms[j].symbol} == {"C", "O"})
    n_cc = sum(1 for (i, j), o in mol.bonds.items() if o in (2.0, 3.0) and
               mol.atoms[i].symbol == "C" and mol.atoms[j].symbol == "C")
    other = sum(v for k, v in c.items() if k not in ("C", "H", "O", "N", "S"))
    return f"ACYC|O{c.get('O', 0)}N{c.get('N', 0)}S{c.get('S', 0)}X{other}|CO{n_co}|CC{n_cc}"


def scaffold_key(mol: Mol, acyclic_mode: str = "signature") -> str:
    """Group key for scaffold splitting.

    Ring-containing molecules -> hash of the Murcko-style framework (components
    sorted).  Acyclic molecules (empty scaffold) are handled explicitly:
    ``signature``  -> coarse functional signature (heteroatom counts, C=O, C=C),
    ``singleton``  -> each acyclic molecule is its own group.
    """
    atoms = murcko_atoms(mol)
    if not atoms:
        if acyclic_mode == "signature":
            return acyclic_signature(mol)
        return "SINGLE|" + _wl_hash(mol, range(len(mol.atoms))) + f"|{mol.smiles}"
    comps = []
    for comp in mol.components():
        sub = [i for i in comp if i in atoms]
        if sub:
            comps.append(_wl_hash(mol, sub))
    return "SCAF|" + "+".join(sorted(comps))


def graph_hash(mol: Mol) -> str:
    """Isomorphism-invariant (WL) identity of the whole molecule incl. H counts."""
    return hashlib.md5((_wl_hash(mol, range(len(mol.atoms))) + "|" + mol.formula()).encode()).hexdigest()[:16]
