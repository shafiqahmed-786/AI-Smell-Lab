"""API contract tests.  Run against the stdlib server always, and against the FastAPI app when FastAPI is installed
(the same assertions validate both implementations)."""
import http.client
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import pytest

from api import services as S
from api.stdlib_server import make_server
from smell_lab import config as C

_tmp_hist = Path(tempfile.mkdtemp())
C.HISTORY_DIR = _tmp_hist                       # never write test runs into the project's history
HAVE_FASTAPI = importlib.util.find_spec("fastapi") is not None and importlib.util.find_spec("httpx") is not None
BOUNDARY = "----smelllabtest"


class StdClient:
    name = "stdlib"

    def __init__(self):
        self.srv = make_server("127.0.0.1", 0, warm=False)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def request(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, (json.loads(data) if data else None), dict((k.lower(), v) for k, v in r.getheaders())

    def get(self, path, headers=None):
        return self.request("GET", path, headers=headers)

    def post(self, path, payload=None, raw=None, headers=None):
        h = {"Content-Type": "application/json", **(headers or {})}
        return self.request("POST", path, raw if raw is not None else json.dumps(payload), h)

    def upload(self, path, filename, content, **fields):
        parts = []
        for k, v in fields.items():
            parts.append(f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        parts.append(f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: text/csv\r\n\r\n'.encode() + content + b"\r\n")
        parts.append(f"--{BOUNDARY}--\r\n".encode())
        return self.request("POST", path, b"".join(parts), {"Content-Type": f"multipart/form-data; boundary={BOUNDARY}"})

    def options(self, path, origin):
        return self.request("OPTIONS", path, headers={"Origin": origin, "Access-Control-Request-Method": "POST"})


class FastApiClient(StdClient):
    name = "fastapi"

    def __init__(self):
        from fastapi.testclient import TestClient

        from api.main import app
        self.tc = TestClient(app)

    def request(self, method, path, body=None, headers=None):
        r = self.tc.request(method, path, content=body, headers=headers or {})
        return r.status_code, (r.json() if r.content else None), {k.lower(): v for k, v in r.headers.items()}


_clients: list[StdClient | FastApiClient] = []


def clients():
    if not _clients:
        _clients.append(StdClient())
        if HAVE_FASTAPI:
            _clients.append(FastApiClient())
    return _clients


def each(fn):
    def run():
        for c in clients():
            fn(c)
    run.__name__ = fn.__name__
    return run


V1 = "/api/v1"
BAD_ARTIFACTS = not (C.SMELL_MODEL_DIR / "bundle.joblib").exists()
needs_models = pytest.mark.skipif(BAD_ARTIFACTS, reason="model artifacts missing")


@needs_models
@each
def test_health_reports_models_artifacts_and_request_id(c):
    st, body, h = c.get(f"{V1}/health", headers={"X-Request-ID": "abc123"})
    assert st == 200 and body["status"] == "ok" and body["api_version"] == S.API_VERSION
    assert all(body["artifacts"].values()) and h["x-request-id"] == "abc123"


@needs_models
def test_startup_warm_up_loads_every_component_once():
    S.REG.reset()
    status = S.warm_up()
    assert status == {"molecular": "ok", "enose": "ok", "similarity": "ok", "recipes": "ok"}
    a = S.predictor()
    assert S.predictor() is a                      # singleton: never reloaded per request


@needs_models
@each
def test_samples_returns_six_recipes_with_components(c):
    st, body, _ = c.get(f"{V1}/samples")
    assert st == 200 and [s["name"] for s in body["samples"]] == C.SAMPLE_LABELS
    assert all(abs(sum(x["weight"] for x in s["components"]) - 1) < 1e-9 for s in body["samples"]) and "SIMULATION" in body["simulation_notice"]


@needs_models
@each
def test_overview_numbers_come_from_artifacts(c):
    st, o, _ = c.get(f"{V1}/overview")
    meta = json.loads((C.SMELL_MODEL_DIR / "metadata.json").read_text())
    assert st == 200 and o["dataset"]["molecules"] == 4983 and o["dataset"]["descriptors"] == 138
    assert o["molecular_model"]["scaffold_test"]["roc_auc_macro"] == meta["test_metrics_scaffold"]["roc_auc_macro"]
    assert o["molecular_model"]["v1_published"]["roc_auc_macro"] == 0.8284 and o["enose"]["mode"] == "simulation"


@needs_models
@each
def test_sniff_full_workflow_is_real_and_reproducible(c):
    st, a, _ = c.post(f"{V1}/sniff", {"sample": "Coffee", "sniffs": 5, "seed": 7})
    st2, b, _ = c.post(f"{V1}/sniff", {"sample": "Coffee", "sniffs": 5, "seed": 7})
    assert st == 200 and a == b and a["status"] == "simulation"
    assert len(a["sensor"]["channels"]) == 8 and all(0 <= ch["value"] <= 1 for ch in a["sensor"]["channels"])
    assert a["enose"]["prediction"] and set(x["label"] for x in a["enose"]["class_scores"]) == set(C.SAMPLE_LABELS)
    assert len(a["molecular"]["top"]) == 10 and len(a["molecular"]["components"]) == 5 and "separation_note" in a["molecular"]
    st3, d, _ = c.post(f"{V1}/sniff", {"sample": "Coffee", "sniffs": 5, "seed": 8})
    assert d["sensor"]["channels"] != a["sensor"]["channels"]


@needs_models
@each
def test_sniff_validation_errors_are_structured(c):
    for payload, code in (({"sample": "Tea"}, "unknown_sample"), ({"sample": "Coffee", "sniffs": 99}, "invalid_parameter"), ({"sample": "Coffee", "seed": -1}, "invalid_parameter")):
        st, body, h = c.post(f"{V1}/sniff", payload)
        assert st == 422 and body["error"]["code"] in (code, "validation_error") and body["error"]["message"] and "x-request-id" in h


@needs_models
@each
def test_molecule_predict_returns_all_parts(c):
    st, m, _ = c.post(f"{V1}/molecules/predict", {"smiles": "COc1cc(C=O)ccc1O", "top_k": 10, "similar_k": 3})
    assert st == 200 and m["properties"]["formula"] == "C8H8O3" and abs(m["properties"]["mol_weight"] - 152.149) < 0.03
    assert len(m["predictions"]) == 10 and m["n_descriptors"] == 138 and m["predictions"][0]["value"] >= m["predictions"][-1]["value"]
    assert len(m["graph"]["atoms"]) == 11 and len(m["graph"]["bonds"]) == 11 and m["in_reference_set"] and len(m["similar"]) == 3
    assert m["explanation"]["disclaimer"]["chemical_interpretation"] and m["value_kind"] in ("calibrated_probability", "model_score")
    assert m["structure_svg"] is None or m["structure_svg"].startswith("<")


@needs_models
@each
def test_molecule_predict_invalid_smiles_gives_validation_message(c):
    for bad in ("not a smiles", "C1CC", "[Xx]"):
        st, body, _ = c.post(f"{V1}/molecules/predict", {"smiles": bad})
        assert st == 422 and body["error"]["code"] == "invalid_smiles" and "Invalid SMILES" in body["error"]["message"]
    st, body, _ = c.post(f"{V1}/molecules/predict", {"smiles": ""})
    assert st == 422
    st, body, _ = c.post(f"{V1}/molecules/predict", {"smiles": "CCO", "explain_label": "nonsense"})
    assert st == 422 and body["error"]["code"] == "unknown_descriptor"


@needs_models
@each
def test_unknown_molecule_is_not_flagged_as_in_reference_set(c):
    st, m, _ = c.post(f"{V1}/molecules/predict", {"smiles": "CCc1ccc(OC(C)=O)cc1"})
    assert st == 200 and not m["in_reference_set"] and m["reference_annotations"] == []


@needs_models
@each
def test_batch_upload_validates_rows_and_exports_csv(c):
    st, b, _ = c.upload(f"{V1}/molecules/batch", "m.csv", b"name,SMILES\nvanillin,COc1cc(C=O)ccc1O\nbad,zzz\nethanol,CCO\nblank,\n", top_k="3", include_all="false")
    assert st == 200 and b["summary"]["n_rows"] == 4 and b["summary"]["n_valid"] == 2 and b["summary"]["n_invalid"] == 2 and b["stored"] is False
    assert b["rows"][1]["valid"] is False and b["rows"][0]["top1_descriptor"] and b["csv"].startswith("row,")
    st, full, _ = c.upload(f"{V1}/molecules/batch", "m.csv", b"smiles\nCCO\n", top_k="2", include_all="true")
    assert st == 200 and full["csv"].splitlines()[0].count(",") > 138


@needs_models
@each
def test_batch_rejects_bad_uploads(c):
    assert c.upload(f"{V1}/molecules/batch", "m.csv", b"a,b\n1,2\n")[0] == 422
    assert c.upload(f"{V1}/molecules/batch", "m.csv", b"smiles\n")[0] == 422
    st, body, _ = c.upload(f"{V1}/molecules/batch", "m.csv", b"x" * (C.MAX_UPLOAD_BYTES + 10))
    assert st == 413 and body["error"]["code"] in ("invalid_upload", "payload_too_large")
    assert c.upload(f"{V1}/molecules/batch", "m.csv", b"smiles\n" + b"CCO\n" * (C.MAX_BATCH_ROWS + 1))[0] == 422
    assert c.upload(f"{V1}/molecules/batch", "m.csv", b"smiles\nCCO\n", top_k="50")[0] == 422


@needs_models
@each
def test_mixture_prediction_sensor_and_sweep(c):
    comps = [{"name": "Isoamyl acetate", "smiles": "CC(C)CCOC(C)=O", "weight": 1}, {"name": "Vanillin", "smiles": "COc1cc(C=O)ccc1O", "weight": 3}]
    st, m, _ = c.post(f"{V1}/mixtures/predict", {"components": comps, "seed": 3})
    assert st == 200 and abs(sum(m["weights"]) - 1) < 1e-9 and m["weights"][1] == 0.75 and "validated" in m["weight_note"]
    assert len(m["sensor"]["mean"]) == 8 and sum(v["count"] for v in m["sensor"]["verdicts"]) == 30 and m["sensor"]["status"] == "simulation"
    assert m["sweep_matrix"]["labels"] and len(m["sweep_matrix"]["values"][0]) == 7 and set(m["components"][0]["profile"]) == {r_["label"] for r_ in m["top"]}
    assert len(m["sweep"]) == 7 and m["sweep"][0]["weight_b"] == 0.0 and m["sweep_between"] == ["Isoamyl acetate", "Vanillin"]
    p = S.predictor()
    va, vb = p.predict(comps[0]["smiles"]).values, p.predict(comps[1]["smiles"]).values
    expected = 0.25 * va + 0.75 * vb
    assert abs(m["top"][0]["value"] - float(expected.max())) < 1e-9          # API == domain function, not a re-implementation


@needs_models
@each
def test_mixture_validation(c):
    ok = {"name": "a", "smiles": "CCO", "weight": 1}
    assert c.post(f"{V1}/mixtures/predict", {"components": []})[0] == 422
    st, body, _ = c.post(f"{V1}/mixtures/predict", {"components": [ok, {"name": "bad", "smiles": "zzz", "weight": 1}]})
    assert st == 422 and body["error"]["code"] in ("invalid_smiles", "validation_error")
    assert c.post(f"{V1}/mixtures/predict", {"components": [{**ok, "weight": 0}]})[0] == 422
    assert c.post(f"{V1}/mixtures/predict", {"components": [{**ok, "weight": -1}]})[0] == 422
    assert c.post(f"{V1}/mixtures/predict", {"components": [ok] * 13})[0] == 422


@needs_models
@each
def test_similarity_search(c):
    st, r, _ = c.post(f"{V1}/molecules/similarity", {"smiles": "CC(C)CCOC(C)=O", "k": 5})
    assert st == 200 and len(r["results"]) == 5 and r["results"][0]["tanimoto"] > 0.9999 and "does not guarantee" in r["caveat"]
    st, r2, _ = c.post(f"{V1}/molecules/similarity", {"smiles": "CC(C)CCOC(C)=O", "k": 5, "exclude_exact": True})
    assert all(x["tanimoto"] < 0.9999 for x in r2["results"])
    assert c.post(f"{V1}/molecules/similarity", {"smiles": "zzz"})[0] == 422


@needs_models
@each
def test_odor_map_serves_real_coordinates(c):
    st, o, _ = c.get(f"{V1}/odor-map")
    assert st == 200 and o["n"] == 4983 == len(o["x"]) == len(o["y"]) == len(o["cluster"]) == len(o["smiles"])
    assert o["summary"]["n_clusters"] == 12 and "not odor similarity" in o["warning"]


@needs_models
@each
def test_research_exposes_artifact_numbers_only(c):
    st, r, _ = c.get(f"{V1}/research")
    res = json.loads((C.MOL_ARTIFACTS / "results.json").read_text())
    assert st == 200 and len(r["configs"]) == len(res) == 30
    sel = r["selected"]
    row = next(x for x in r["configs"] if (x["split"], x["feature_set"], x["model"]) == ("scaffold", sel["feature_set"], sel["model"]))
    assert row["roc_auc_macro"] == next(x for x in res if (x["split"], x["feature_set"], x["model"]) == ("scaffold", sel["feature_set"], sel["model"]))["test"]["roc_auc_macro"]
    assert len(r["per_label"]) == 138 and r["calibration"]["reliability"] and r["manifests"]["molecular"]["dataset"]["sha256"] == C.DATASET_SHA256
    assert r["enose"]["confusion_matrix"]["labels"] and r["v1_published"]["roc_auc_macro"] == 0.8284


@needs_models
@each
def test_enose_simulate_conditions(c):
    st, a, _ = c.post(f"{V1}/enose/simulate", {"sample": "Mint", "condition": "standard", "sniffs": 1, "n_obs": 100, "seed": 5})
    st2, b, _ = c.post(f"{V1}/enose/simulate", {"sample": "Mint", "condition": "increased_noise", "sniffs": 1, "n_obs": 100, "seed": 5})
    assert st == st2 == 200 and 0 <= a["forced_choice_accuracy"] <= 1 and sum(d["count"] for d in a["distribution"]) == 100
    assert b["condition_label"] == "Increased noise" and a["sensor"]["std"] != b["sensor"]["std"] and a["status"] == "simulation"
    assert c.post(f"{V1}/enose/simulate", {"sample": "Mint", "condition": "x"})[0] == 422
    assert c.post(f"{V1}/enose/simulate", {"sample": "Mint", "n_obs": 5})[0] == 422


@needs_models
@each
def test_enose_results_match_artifacts(c):
    st, r, _ = c.get(f"{V1}/enose/results")
    assert st == 200 and len(r["rows"]) == len(json.loads((C.NOSE_ARTIFACTS / "results.json").read_text())) and "novel_mixtures" in r["rows"][0]["scenarios"]


@needs_models
@each
def test_hardware_status_never_claims_a_connected_device(c):
    st, h, _ = c.get(f"{V1}/hardware/status")
    assert st == 200 and h["device_connected"] is False and h["hardware_validated"] is False and h["heater_profile_c"] == [200, 250, 300, 350]
    assert h["readiness"]["real_classification_enabled"] is False and h["readiness"]["blocking_reasons"] and "never opens" in h["connection_note"]
    assert "4 time-multiplexed" in h["representation_note"]


@needs_models
@each
def test_hardware_dry_run_counts_faults_and_is_not_real_data(c):
    st, d, _ = c.post(f"{V1}/hardware/dry-run", {"cycles": 20, "corrupt_every": 9, "fail_gas_every": 13, "seed": 1})
    assert st == 200 and d["mode"] == "simulated_device" and d["counts_as_real_data"] is False
    assert d["counters"]["garbled_lines"] >= 1 and d["counters"]["invalid_rows"] >= 1 and d["rows"]
    assert c.post(f"{V1}/hardware/dry-run", {"cycles": 1})[0] == 422


@needs_models
@each
def test_history_records_runs_without_inputs(c):
    c.post(f"{V1}/sniff", {"sample": "Lemon", "sniffs": 2, "seed": 1})
    st, h, _ = c.get(f"{V1}/history?limit=5")
    assert st == 200 and h["entries"] and h["entries"][0]["kind"] == "sniff" and "inputs" not in h["entries"][0]
    assert c.get(f"{V1}/history?limit=abc")[0] in (422,)


@each
def test_http_semantics_404_405_bad_json_and_cors(c):
    assert c.get(f"{V1}/nope")[0] == 404
    st, body, _ = c.get(f"{V1}/sniff")
    assert st == 405
    st, body, _ = c.post(f"{V1}/sniff", raw="{not json")
    assert st in (400, 422) and body["error"]["code"] in ("invalid_json", "validation_error")
    st, body, _ = c.post(f"{V1}/sniff", raw="[1,2]")
    assert st == 422
    st, _, h = c.get(f"{V1}/health", headers={"Origin": "http://localhost:3000"})
    assert h.get("access-control-allow-origin") == "http://localhost:3000"
    st, _, h = c.get(f"{V1}/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in h


@needs_models
def test_services_work_from_any_working_directory():
    code = "import api.services as S; h=S.health(); print(h['status'], S.samples()['samples'][0]['name'])"
    out = subprocess.run([sys.executable, "-c", code], cwd=tempfile.gettempdir(), env={**os.environ, "PYTHONPATH": str(ROOT)},
                         capture_output=True, text=True, timeout=120)
    assert out.stdout.strip() == "ok Coffee", out.stderr[-400:]


def test_api_does_not_import_streamlit_modules():
    for f in (ROOT / "api").rglob("*.py"):
        if "tests" in f.parts:
            continue
        txt = f.read_text()
        assert "smell_lab.ui" not in txt and "import streamlit" not in txt, f


def test_numpy_values_are_json_native():
    import numpy as np
    out = S.py({"a": np.float32(1.5), "b": np.array([1, 2]), "c": float("nan"), "d": {"e": np.int64(3)}})
    assert json.dumps(out) == '{"a": 1.5, "b": [1, 2], "c": null, "d": {"e": 3}}'


@pytest.mark.skipif(HAVE_FASTAPI, reason="FastAPI is installed: its app is exercised by the tests above")
def test_fastapi_suite_skipped_notice_when_fastapi_missing():
    pytest.skip("FastAPI/httpx not installed: the FastAPI app (api/main.py) has NOT been exercised in this environment")
