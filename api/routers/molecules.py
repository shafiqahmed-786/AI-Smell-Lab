from fastapi import APIRouter

from api import services as S
from api.schemas import MoleculeRequest

router = APIRouter(prefix="/molecules", tags=["molecules"])


@router.post("/predict", summary="Predict odor descriptors for one SMILES")
def predict(body: MoleculeRequest) -> dict:
    return S.molecule_predict(body.model_dump())
