"""Dependency-free HTTP server exposing the SAME /api/v1 contract as the FastAPI app (api.main).

Purpose: (1) a fallback if FastAPI cannot be installed, (2) the server used by the offline browser tests in
the authoring sandbox, where FastAPI/uvicorn were not available.  Business logic lives in api.services.

    python -m api.stdlib_server --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import argparse
import email.policy
import json
import logging
import os
import time
import traceback
import uuid
from collections.abc import Callable
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, cast
from urllib.parse import parse_qs, urlparse

from api import services as S
from smell_lab import config as C

log = logging.getLogger("api.stdlib")
MAX_BODY = C.MAX_UPLOAD_BYTES + 1024 * 1024
DEFAULT_ORIGINS = "http://localhost:3000,http://127.0.0.1:3000"


def allowed_origins() -> list[str]:
    return [o.strip() for o in os.environ.get("SMELL_LAB_CORS_ORIGINS", DEFAULT_ORIGINS).split(",") if o.strip()]


def parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, str], dict[str, tuple[str, bytes]]]:
    from email.parser import BytesParser
    msg = cast(EmailMessage, BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + content_type.encode() + b"\r\nMIME-Version: 1.0\r\n\r\n" + body))
    if not msg.is_multipart():
        raise S.ApiError(400, "invalid_multipart", "request is not valid multipart/form-data")
    fields: dict[str, str] = {}
    files: dict[str, tuple[str, bytes]] = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not isinstance(name, str) or not name:
            continue
        data = part.get_payload(decode=True)
        if not isinstance(data, bytes):
            raise S.ApiError(400, "invalid_multipart", "multipart fields must contain byte payloads")
        fn = part.get_filename()
        if fn is not None:
            files[name] = (fn, data)
        else:
            fields[name] = data.decode("utf-8", "replace")
    return fields, files


def _truthy(v: str | None) -> bool:
    return str(v).lower() in ("1", "true", "yes", "on")


def _batch(ctx: dict) -> dict:
    if "file" not in ctx["files"]:
        raise S.ApiError(422, "invalid_upload", "multipart field 'file' (a CSV) is required", {"field": "file"})
    f = ctx["fields"]
    try:
        top_k = int(f.get("top_k", 5))
    except ValueError as e:
        raise S.ApiError(422, "invalid_parameter", "'top_k' must be an integer", {"field": "top_k"}) from e
    return S.molecule_batch(ctx["files"]["file"][1], top_k, _truthy(f.get("include_all")), f.get("column") or None)


def _history(ctx: dict) -> dict:
    try:
        return S.history(int(ctx["query"].get("limit", ["50"])[0]))
    except ValueError as e:
        raise S.ApiError(422, "invalid_parameter", "'limit' must be an integer", {"field": "limit"}) from e


ROUTES: dict[tuple[str, str], Callable[[dict], dict]] = {
    ("GET", "/api/v1/health"): lambda c: S.health(),
    ("GET", "/api/v1/overview"): lambda c: S.overview(),
    ("GET", "/api/v1/samples"): lambda c: S.samples(),
    ("POST", "/api/v1/sniff"): lambda c: S.sniff(c["json"]),
    ("POST", "/api/v1/molecules/predict"): lambda c: S.molecule_predict(c["json"]),
    ("POST", "/api/v1/molecules/batch"): _batch,
    ("POST", "/api/v1/mixtures/predict"): lambda c: S.mixture_predict(c["json"]),
    ("POST", "/api/v1/molecules/similarity"): lambda c: S.similarity(c["json"]),
    ("GET", "/api/v1/odor-map"): lambda c: S.odor_map(),
    ("POST", "/api/v1/enose/simulate"): lambda c: S.enose_simulate(c["json"]),
    ("GET", "/api/v1/enose/results"): lambda c: S.enose_results(),
    ("GET", "/api/v1/research"): lambda c: S.research(),
    ("GET", "/api/v1/hardware/status"): lambda c: S.hardware_status(),
    ("POST", "/api/v1/hardware/dry-run"): lambda c: S.hardware_dry_run(c["json"]),
    ("GET", "/api/v1/history"): _history,
}
PATHS = {p for _, p in ROUTES}


class Handler(BaseHTTPRequestHandler):
    server_version = "SmellLabAPI/2.1"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:  # silence default stderr access log; we log structured lines
        pass

    def _cors(self) -> None:
        origin = self.headers.get("Origin")
        if origin and (origin in allowed_origins() or "*" in allowed_origins()):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type,X-Request-ID")
        self.send_header("Access-Control-Expose-Headers", "X-Request-ID")

    def _send(self, status: int, payload: dict, rid: str) -> None:
        body = json.dumps(payload, separators=(",", ":")).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Request-ID", rid)
        self.send_header("Cache-Control", "no-store")
        self._cors()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self._cors()
        self.end_headers()

    def _handle(self) -> None:
        t0 = time.time()
        rid = self.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        u = urlparse(self.path)
        status = 500
        try:
            if u.path == "/":
                status = 200
                return self._send(200, {"service": "AI Smell Lab API", "version": S.API_VERSION, "docs": "see /api/v1/health", "server": "stdlib fallback"}, rid)
            route = ROUTES.get((self.command, u.path))
            if route is None:
                if u.path in PATHS:
                    raise S.ApiError(405, "method_not_allowed", f"{self.command} not allowed on {u.path}")
                raise S.ApiError(404, "not_found", f"no such endpoint: {u.path}")
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                raise S.ApiError(413, "payload_too_large", f"request body larger than {MAX_BODY // (1024 * 1024)} MB")
            body = self.rfile.read(length) if length else b""
            ctype = self.headers.get("Content-Type", "")
            ctx: dict[str, Any] = {"query": parse_qs(u.query), "json": {}, "fields": {}, "files": {}}
            if self.command == "POST":
                if ctype.startswith("multipart/form-data"):
                    ctx["fields"], ctx["files"] = parse_multipart(ctype, body)
                elif body:
                    try:
                        ctx["json"] = json.loads(body)
                    except json.JSONDecodeError as e:
                        raise S.ApiError(400, "invalid_json", f"request body is not valid JSON: {e.msg}") from e
                    if not isinstance(ctx["json"], dict):
                        raise S.ApiError(422, "invalid_body", "JSON body must be an object")
            payload = route(ctx)
            status = 200
            self._send(200, payload, rid)
        except S.ApiError as e:
            status = e.status
            self._send(e.status, {"error": {**e.to_dict(), "request_id": rid}}, rid)
        except Exception:
            log.error("unhandled error rid=%s\n%s", rid, traceback.format_exc())
            self._send(500, {"error": {"code": "internal_error", "message": "unexpected server error", "details": {}, "request_id": rid}}, rid)
        finally:
            log.info("method=%s path=%s status=%s ms=%.0f rid=%s", self.command, u.path, status, (time.time() - t0) * 1000, rid)

    do_GET = do_POST = _handle  # noqa: N815


def make_server(host: str = "127.0.0.1", port: int = 8000, warm: bool = True) -> ThreadingHTTPServer:
    if warm:
        log.info("warm-up: %s", S.warm_up())
    srv = ThreadingHTTPServer((host, port), Handler)
    srv.daemon_threads = True
    return srv


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s level=%(levelname)s logger=%(name)s msg=%(message)s")
    srv = make_server(a.host, a.port)
    print(f"AI Smell Lab API (stdlib server) listening on http://{a.host}:{a.port}  (CORS origins: {allowed_origins()})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
