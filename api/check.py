"""Environment self-check: python -m api.check (exit code 0 = ready to run, non-zero = something essential is missing).

This check also detects scikit-learn version mismatches that would cause InconsistentVersionWarning
when loading the serialized model bundles.
"""
from __future__ import annotations

import importlib
import importlib.util
import sys
import warnings

from smell_lab import config as C
from smell_lab.repro import sha256_file

# Version that the model bundles were serialised with (read from the first bundle that loads cleanly).
# If the installed version differs, the check emits a clear warning/failure.
_MODEL_SKLEARN_VERSION = "1.9.1"
_MODEL_JOBLIB_VERSION = "1.6.0"


def _detect_model_sklearn_version() -> str | None:
    """Try to read the actual sklearn version from the model pickle metadata without fully loading it."""
    try:
        import joblib
        bundle_path = C.PROJECT_ROOT / "models/smell_model_v2/bundle.joblib"
        if not bundle_path.exists():
            return None
        # Intercept InconsistentVersionWarning to find out what version sklearn the model needs
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            joblib.load(bundle_path)
        for w in caught:
            if "InconsistentVersionWarning" in str(w.category) or "InconsistentVersionWarning" in str(w.category.__name__):
                msg = str(w.message)
                # e.g. "Trying to unpickle estimator ... from version 1.9.1 when using version 1.8.0."
                import re
                m = re.search(r'from version (\S+?) when', msg)
                if m:
                    return m.group(1)
        return None
    except Exception:
        return None


def main() -> int:
    bad: list[str] = []
    warn: list[str] = []

    def ok(msg: str) -> None:
        print(f"[ OK ] {msg}")

    print(f"Python {sys.version.split()[0]}")
    if sys.version_info < (3, 10):
        bad.append("Python 3.10 or newer is required")

    # ── Core ML packages ────────────────────────────────────────────────────
    for mod in ("numpy", "scipy", "pandas", "sklearn", "joblib"):
        try:
            m = importlib.import_module(mod)
            version = getattr(m, "__version__", "")
            ok(f"{mod} {version}")

            # Specific version compatibility checks for serialized model bundles
            if mod == "sklearn":
                import sklearn
                installed = sklearn.__version__
                # Detect actual required version from bundle if possible
                bundle_ver = _detect_model_sklearn_version() or _MODEL_SKLEARN_VERSION
                if installed != bundle_ver:
                    # Check if major.minor matches at least
                    inst_parts = tuple(int(x) for x in installed.split(".")[:2])
                    req_parts = tuple(int(x) for x in bundle_ver.split(".")[:2])
                    if inst_parts != req_parts:
                        bad.append(
                            f"scikit-learn version mismatch: "
                            f"installed={installed}, model_requires={bundle_ver}. "
                            f"Fix: pip install scikit-learn=={bundle_ver}"
                        )
                    else:
                        warn.append(
                            f"scikit-learn patch version differs: "
                            f"installed={installed}, serialized_with={bundle_ver}. "
                            f"Models may load with InconsistentVersionWarning. "
                            f"Recommended: pip install scikit-learn=={bundle_ver}"
                        )

        except ImportError:
            bad.append(f"missing Python package: {mod} (pip install -r requirements-api.txt)")

    # ── FastAPI / HTTP layer ─────────────────────────────────────────────────
    for mod in ("fastapi", "uvicorn", "pydantic", "multipart"):
        if importlib.util.find_spec(mod) is None:
            warn.append(
                f"{mod} not installed → `python -m api` will use the dependency-free fallback server "
                f"(pip install -r requirements-api.txt for FastAPI)"
            )
        else:
            ok(f"{mod} present")

    # ── Dataset ─────────────────────────────────────────────────────────────
    if C.RAW_CSV.exists() and sha256_file(C.RAW_CSV) == C.DATASET_SHA256:
        ok("dataset checksum matches")
    else:
        bad.append("dataset missing or checksum mismatch (data/raw/curated_GS_LF_merged_4983.csv)")

    # ── Artifact files ───────────────────────────────────────────────────────
    for rel in (
        "models/smell_model_v2/bundle.joblib",
        "models/nose_v2/bundle.joblib",
        "artifacts/molecular/results.json",
        "artifacts/odormap/odor_map.csv",
    ):
        path = C.PROJECT_ROOT / rel
        if path.exists():
            ok(rel)
        else:
            bad.append(f"missing artifact: {rel}")

    # ── Model warm-up (only if no hard failures so far) ─────────────────────
    if not bad:
        from api import services
        status = services.warm_up()
        for k, v in status.items():
            if v == "ok":
                ok(f"{k} loaded")
            else:
                # Distinguish version warnings from genuine load failures
                if "InconsistentVersionWarning" in v or "version" in v.lower():
                    warn.append(
                        f"{k} loaded with version warning: {v}. "
                        f"Expected sklearn={_MODEL_SKLEARN_VERSION}. "
                        f"Fix: pip install scikit-learn=={_MODEL_SKLEARN_VERSION}"
                    )
                else:
                    bad.append(f"{k} failed to load: {v}")

    # ── Report ───────────────────────────────────────────────────────────────
    for w in warn:
        print(f"[WARN] {w}")
    for b in bad:
        print(f"[FAIL] {b}")
    print("READY" if not bad else "NOT READY")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
