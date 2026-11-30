from fastapi import APIRouter

from api import services as S
from api.schemas import EnoseSimulateRequest

router = APIRouter(prefix="/enose", tags=["enose"])


@router.post("/simulate", summary="Run a simulated e-nose experiment under a chosen condition")
def simulate(body: EnoseSimulateRequest) -> dict:
    return S.enose_simulate(body.model_dump())


@router.get("/results", summary="Recorded held-out stress-test results")
def results() -> dict:
    return S.enose_results()
