from fastapi import APIRouter

from api import services as S
from api.schemas import SniffRequest

router = APIRouter(tags=["sniff"])


@router.post("/sniff", summary="Full sniff workflow: simulated sensors + e-nose model + molecular mixture prediction")
def sniff(body: SniffRequest) -> dict:
    return S.sniff(body.model_dump())
