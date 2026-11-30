from fastapi import APIRouter

from api import services as S

router = APIRouter(tags=["research"])


@router.get("/research", summary="Benchmarks, calibration, per-label metrics, e-nose results, manifests")
def research() -> dict:
    return S.research()
