from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from api import services as S
from smell_lab import config as C

router = APIRouter(prefix="/molecules", tags=["batch"])


@router.post("/batch", summary="Batch CSV prediction (10 MB / 5,000 rows; nothing is stored)")
def batch(file: Annotated[UploadFile, File()], top_k: int = Form(5), include_all: bool = Form(False),
          column: str | None = Form(None)) -> dict:
    data = file.file.read(C.MAX_UPLOAD_BYTES + 1)
    return S.molecule_batch(data, top_k, include_all, column or None)
