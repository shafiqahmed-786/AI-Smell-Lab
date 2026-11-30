"""python -m api [--fallback] [--host H] [--port P]: start FastAPI (uvicorn) or, with --fallback / if FastAPI is missing, the stdlib server."""
import argparse
import importlib.util
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--fallback", action="store_true", help="force the dependency-free stdlib server")
    a = ap.parse_args()
    have = all(importlib.util.find_spec(m) for m in ("fastapi", "uvicorn"))
    if a.fallback or not have:
        if not have and not a.fallback:
            print("FastAPI/uvicorn not installed -> starting the stdlib fallback server "
                  "(pip install -r requirements-api.txt for FastAPI).", file=sys.stderr)
        from api.stdlib_server import main as stdlib_main
        return stdlib_main(["--host", a.host, "--port", str(a.port)])
    import uvicorn
    uvicorn.run("api.main:app", host=a.host, port=a.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
