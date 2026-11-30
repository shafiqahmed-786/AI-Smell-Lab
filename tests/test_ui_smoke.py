"""UI smoke tests.  Real Streamlit -> AppTest; otherwise execute pages against tests/streamlit_stub.py."""
import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pytest

from smell_lab import config as C

HAVE_STREAMLIT = importlib.util.find_spec("streamlit") is not None
MODELS = (C.SMELL_MODEL_DIR / "bundle.joblib").exists() and (C.NOSE_MODEL_DIR / "bundle.joblib").exists()
PAGES = ["home", "sniff_lab", "molecule_explorer", "batch_analyzer", "mixture_lab", "similarity", "odor_map",
         "electronic_nose", "research_dashboard", "hardware_lab", "about"]
LABELS = ["Home", "Sniff Lab", "Molecule Explorer", "Batch Analyzer", "Mixture Lab", "Molecular Similarity", "Odor Map",
          "Electronic Nose", "Research Dashboard", "Hardware Lab", "About & Limitations"]


@pytest.mark.skipif(not HAVE_STREAMLIT, reason="real streamlit not installed")
@pytest.mark.parametrize("label", LABELS)
def test_apptest_every_page_renders_without_exception(label):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=120).run()
    at.sidebar.radio[0].set_value(label).run()
    assert not at.exception, [e.value for e in at.exception]


def _run_pages_on_stub(pressed=()):
    import streamlit_stub
    st = streamlit_stub.install()
    st.pressed = set(pressed)
    from smell_lab.ui import pages
    for name in PAGES:
        getattr(pages, name)()
    return st


@pytest.mark.skipif(HAVE_STREAMLIT or not MODELS, reason="stub smoke test only when streamlit is absent and models exist")
def test_all_pages_execute_on_stub_without_errors():
    st = _run_pages_on_stub()
    errors = [c for c in st.calls if c[0] == "error"]
    assert not errors, errors


@pytest.mark.skipif(HAVE_STREAMLIT or not MODELS, reason="stub smoke test only when streamlit is absent and models exist")
def test_sniff_and_hardware_dry_run_paths_execute_on_stub():
    st = _run_pages_on_stub(pressed={"Run sniff", "Dry run with the simulated device (never counts as real data)"})
    assert st.session_state["last_sniff"]["pred"]["prediction"]
    assert not [c for c in st.calls if c[0] == "error"]
