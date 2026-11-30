from fastapi import APIRouter

from api import services as S
from api.schemas import DryRunRequest

router = APIRouter(prefix="/hardware", tags=["hardware"])


@router.get("/status", summary="Serial ports, readiness gate, heater profile (never claims a device is connected)")
def status() -> dict:
    return S.hardware_status()


@router.post("/dry-run", summary="Acquisition dry run with the simulated device (never counts as real data)")
def dry_run(body: DryRunRequest) -> dict:
    return S.hardware_dry_run(body.model_dump())
