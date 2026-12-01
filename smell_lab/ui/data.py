"""Cached loaders for the UI.  Every number shown in the UI is read from artifacts or computed live."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import streamlit as st

from smell_lab import config as C


def read_json(path: Path) -> Any | None:
    return json.loads(path.read_text()) if path.exists() else None


@st.cache_resource(show_spinner=False)
def predictor():
    from smell_lab.molecular.predict import SmellPredictor
    return SmellPredictor.load()


@st.cache_resource(show_spinner=False)
def nose():
    from smell_lab.enose.inference import NoseModel
    return NoseModel.load()


@st.cache_resource(show_spinner=False)
def sim_index():
    from smell_lab.molecular.similarity import SimilarityIndex
    return SimilarityIndex.from_dataset()


@st.cache_resource(show_spinner=False)
def recipes():
    from smell_lab.enose.compounds import load_recipes
    return load_recipes(C.SAMPLES_JSON)


@st.cache_resource(show_spinner=False)
def explainer():
    from smell_lab.molecular.explain import Explainer
    return Explainer(predictor())


def try_depict(smiles: str):
    """Structure image if RDKit is installed (optional dependency); otherwise None."""
    try:
        from rdkit import Chem
        from rdkit.Chem import Draw
    except ImportError:
        return None
    mol = Chem.MolFromSmiles(smiles)
    return Draw.MolToImage(mol, size=(360, 260)) if mol is not None else None
