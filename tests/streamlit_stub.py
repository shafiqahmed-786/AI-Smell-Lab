"""Minimal stand-in for ``streamlit`` used ONLY when the real package is unavailable.

It lets the page functions execute end-to-end (catching NameErrors, wrong calls into project code,
bad data handling) but it does NOT validate Streamlit API usage or rendering.  When real Streamlit is
installed, tests/test_ui_smoke.py uses streamlit.testing.v1.AppTest instead.
"""
from __future__ import annotations

import sys
import types


class _Ctx:
    def __init__(self, st): self._st = st
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def __getattr__(self, name): return getattr(self._st, name)


class Stub(types.ModuleType):
    def __init__(self):
        super().__init__("streamlit")
        self.session_state: dict = {}
        self.calls: list[tuple[str, tuple]] = []
        self.pressed: set[str] = set()
        self.sidebar = _Ctx(self)

    def _rec(self, name, args): self.calls.append((name, args))

    # --- inputs
    def selectbox(self, label, options, index=0, **k): self._rec("selectbox", (label,)); return list(options)[index]
    def radio(self, label, options, index=0, **k): self._rec("radio", (label,)); return list(options)[index]
    def slider(self, label, min_value=0, max_value=1, value=None, step=None, **k): return min_value if value is None else value
    def number_input(self, label, min_value=None, max_value=None, value=0, **k): return value
    def text_input(self, label, value="", **k): return value
    def text_area(self, label, value="", **k): return value
    def checkbox(self, label, value=False, **k): return value
    def button(self, label, **k): return label in self.pressed
    def download_button(self, *a, **k): return False
    def file_uploader(self, *a, **k): return None
    # --- layout
    def columns(self, spec, **k): return [_Ctx(self) for _ in range(spec if isinstance(spec, int) else len(spec))]
    def tabs(self, names): return [_Ctx(self) for _ in names]
    def expander(self, *a, **k): return _Ctx(self)
    def spinner(self, *a, **k): return _Ctx(self)
    # --- caching
    def cache_resource(self, *a, **k):
        if a and callable(a[0]): return a[0]
        return lambda f: f
    cache_data = cache_resource
    def rerun(self): self._rec("rerun", ())
    def stop(self): self._rec("stop", ())
    def pyplot(self, fig, **k):
        import matplotlib.pyplot as plt
        plt.close(fig); self._rec("pyplot", ())
    def __getattr__(self, name):                         # every other API call is recorded and ignored
        if name.startswith("__"): raise AttributeError(name)
        return lambda *a, **k: self._rec(name, a)


def install() -> Stub:
    stub = Stub()
    sys.modules["streamlit"] = stub
    for m in [m for m in sys.modules if m.startswith("smell_lab.ui")]:
        del sys.modules[m]
    return stub
