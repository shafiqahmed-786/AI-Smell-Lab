from fastapi import APIRouter

from api import services as S

router = APIRouter(tags=["health"])


@router.get("/health", summary="Backend, model and artifact health")
def health() -> dict:
    return S.health()
