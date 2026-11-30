from fastapi import APIRouter

from api import services as S

router = APIRouter(tags=["odor-map"])


@router.get("/odor-map", summary="PCA odor map coordinates (from artifacts/odormap/odor_map.csv)")
def odor_map() -> dict:
    return S.odor_map()
