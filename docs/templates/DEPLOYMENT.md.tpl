# Deployment

**Nothing has been pushed, released or published.** These are instructions for you to run.

## Local (recommended)
`pip install -r requirements.txt && streamlit run app.py` (models and data are in the repo; no internet needed at runtime).

## Docker (CPU)
```bash
docker build -t ai-smell-lab .
docker run --rm -p 8501:8501 ai-smell-lab
```
The image runs `python -m smell_lab.cli verify` during build. The Dockerfile was **not built** in the authoring sandbox.

## Streamlit Community Cloud (free tier) - feasibility
The app needs only numpy/scipy/pandas/scikit-learn/matplotlib/streamlit (no RDKit, no GPU, no API keys), and the bundles total roughly {{bundle_mb}} MB plus the e-nose bundle, so it should fit typical free-tier limits (limits change; check current Streamlit docs). Steps: push the repository to a **public or private GitHub repo you choose** → create the app at share.streamlit.io pointing at `app.py` → Python 3.12. Before making the repo public: confirm the data licence (see `docs/DATASET.md`), and decide whether to ship `data/raw/*.csv` and `legacy/`.

## Optional extras
`pip install pyserial` (hardware), `pip install rdkit` (structure drawing). RDKit is never required for inference.
