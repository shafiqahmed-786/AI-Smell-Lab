"""Model attribution for odor predictions.

Three things are kept strictly apart in every output:
  * model attribution      - which fingerprint bits pushed a LINEAR model's score up/down;
  * chemical interpretation - NOT provided: attribution is not causal chemistry;
  * experimental evidence   - NONE is implied by anything here.
When the deployed model is non-linear, explanations come from a linear SURROGATE trained on
the same split; its agreement with the deployed model is reported, never assumed.
"""
from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
from scipy.stats import spearmanr

from smell_lab import config as C
from smell_lab.chem.minimol import describe_environment, environment_atoms
from smell_lab.molecular.featurize import DescriptorScaler, assemble, feature_names, load_or_build_features
from smell_lab.molecular.models import build_model
from smell_lab.molecular.predict import SmellPredictor
from smell_lab.molecular.splits import scaffold_split

DISCLAIMER = {"model_attribution": "linear-model coefficient x bit presence; describes the model, not the molecule",
              "chemical_interpretation": "not provided - a high attribution does not mean a substructure causes the smell",
              "experimental_evidence": "none implied"}


def build_surrogate(predictor: SmellPredictor, out: Path | None = None, seed: int = C.RANDOM_SEED) -> dict:
    """Train an unweighted linear model on the SAME scaffold-train split as the deployed model."""
    fb, _, Y, _ = load_or_build_features(C.RAW_CSV, C.PROCESSED_DIR)
    m = predictor.meta["split"]
    sp = scaffold_split(fb.scaffold_keys, Y, seed=m["seed"], n_trials=300)
    fs = predictor.b["feature_set"]
    sc = DescriptorScaler(fb.desc_names).fit(fb.desc[sp.train])
    Xtr, Xva = (assemble(fb.bits[i], fb.desc[i], fs, sc) for i in (sp.train, sp.val))
    sur = build_model("lr_unweighted", seed=seed).fit(Xtr, Y[sp.train])
    ref, alt = predictor.b["model"].scores(Xva), sur.scores(Xva)
    rho = [spearmanr(ref[:, l], alt[:, l])[0] for l in range(ref.shape[1]) if ref[:, l].std() > 0 and alt[:, l].std() > 0]
    fidelity = float(np.nanmean(rho))
    pack = {"surrogate": sur, "scaler": sc, "feature_set": fs, "fidelity_mean_spearman_val": fidelity,
            "deployed_model_is_linear": predictor.b["model"].kind == "linear"}
    out = out or (C.SMELL_MODEL_DIR / "surrogate.joblib")
    joblib.dump(pack, out, compress=("zlib", 6))
    return {"path": str(out), "fidelity_mean_spearman_val": fidelity}


class Explainer:
    def __init__(self, predictor: SmellPredictor, pack: dict | None = None):
        self.p = predictor
        if predictor.b["model"].kind == "linear":
            self.lin, self.fidelity, self.surrogate = predictor.b["model"], 1.0, False
        else:
            path = C.SMELL_MODEL_DIR / "surrogate.joblib"
            if pack is None:
                if not path.exists():
                    raise FileNotFoundError("run: python -m smell_lab.cli build-explainer")
                pack = joblib.load(path)
            self.lin, self.fidelity, self.surrogate = pack["surrogate"], pack["fidelity_mean_spearman_val"], True

    def explain(self, smiles: str, label: str, top_n: int = 8) -> dict:
        l = self.p.labels.index(label)
        mol, x, info = self.p.featurize(smiles)
        contrib = self.lin.coef_[l] * x[0]
        present = np.where(x[0][:2048] > 0)[0]
        ranked = sorted(present, key=lambda b: -abs(contrib[b]))[:top_n]
        atom_score = np.zeros(len(mol.atoms))
        rows = []
        for b in ranked:
            envs = info.get(int(b), [])
            for center, r in envs:
                atoms = environment_atoms(mol, center, r)
                for a in atoms:
                    atom_score[a] += contrib[b] / (len(atoms) * len(envs))
            rows.append({"bit": int(b), "contribution": float(contrib[b]),
                         "environments": [describe_environment(mol, c, r) for c, r in envs[:3]]})
        return {"label": label, "bit_contributions": rows,
                "atom_attribution": {f"{i}:{mol.atom_label(i)}": float(v) for i, v in enumerate(atom_score) if abs(v) > 1e-9},
                "descriptor_contributions_(coef_x_zscore)": {n: float(contrib[2048 + j]) for j, n in enumerate(
                    feature_names(self.p.b["feature_set"])[2048:])},
                "explanation_source": "linear surrogate (not the deployed model)" if self.surrogate else "deployed linear model",
                "surrogate_fidelity_mean_spearman": self.fidelity, "disclaimer": DISCLAIMER}
