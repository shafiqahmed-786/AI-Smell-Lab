from fastapi import APIRouter

from api import services as S
from api.schemas import MixtureRequest

router = APIRouter(prefix="/mixtures", tags=["mixtures"])


@router.post("/predict", summary="Weighted mixture prediction, simulated sensor response and ratio sweep")
def predict(body: MixtureRequest) -> dict:
    return S.mixture_predict(body.model_dump())
