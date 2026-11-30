from fastapi import APIRouter, Query

from api import services as S

router = APIRouter(tags=["overview"])


@router.get("/overview", summary="Dataset, model and benchmark metadata (from verified artifacts)")
def overview() -> dict:
    return S.overview()


@router.get("/samples", summary="The six preset smell recipes")
def samples() -> dict:
    return S.samples()


@router.get("/history", summary="Local experiment history (no accounts, no raw uploads)")
def history(limit: int = Query(50, ge=1, le=500)) -> dict:
    return S.history(limit)
