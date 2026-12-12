"""FastAPI application.  Run:  uvicorn api.main:app --host 127.0.0.1 --port 8000   (or: python -m api)

NOT executed in the authoring sandbox (FastAPI/uvicorn/pydantic were not installable offline); the identical
service layer and contract are exercised through api.stdlib_server.  api/tests run against this app too when
FastAPI is installed.
"""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from api import services as S
from api.dependencies import cors_origin_regex, cors_origins
from api.routers import batch, enose, hardware, health, mixtures, molecules, odor_map, overview, research, similarity, sniff

log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.warm = await run_in_threadpool(S.warm_up)   # load models once, off the event loop
    log.info("warm-up: %s", app.state.warm)
    yield


app = FastAPI(title="AI Smell Lab API", version=S.API_VERSION, lifespan=lifespan,
              description="Thin HTTP layer over the smell_lab Python package. Molecular outputs are model predictions; "
                          "electronic-nose outputs are SIMULATED. See docs/API.md.")
app.add_middleware(CORSMiddleware, allow_origins=cors_origins(), allow_origin_regex=cors_origin_regex(),
                   allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Content-Type", "X-Request-ID"],
                   expose_headers=["X-Request-ID"])


@app.middleware("http")
async def request_id(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    request.state.rid = rid
    t0 = time.time()
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    log.info("method=%s path=%s status=%s ms=%.0f rid=%s", request.method, request.url.path, response.status_code, (time.time() - t0) * 1000, rid)
    return response


def _err(request: Request, status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details or {},
                                                               "request_id": getattr(request.state, "rid", None)}})


@app.exception_handler(S.ApiError)
async def api_error_handler(request: Request, exc: S.ApiError):
    return _err(request, exc.status, exc.code, exc.message, exc.details)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return _err(request, 422, "validation_error", "request validation failed", {"errors": jsonable_encoder(exc.errors())})


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("unhandled error rid=%s", getattr(request.state, "rid", None))
    return _err(request, 500, "internal_error", "unexpected server error")


for r in (health, overview, sniff, molecules, batch, mixtures, similarity, odor_map, enose, research, hardware):
    app.include_router(r.router, prefix="/api/v1")
