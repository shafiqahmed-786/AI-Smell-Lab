from fastapi import APIRouter

from api import services as S
from api.schemas import SimilarityRequest

router = APIRouter(prefix="/molecules", tags=["similarity"])


@router.post("/similarity", summary="Tanimoto similarity search over the reference set")
def similarity(body: SimilarityRequest) -> dict:
    return S.similarity(body.model_dump())
