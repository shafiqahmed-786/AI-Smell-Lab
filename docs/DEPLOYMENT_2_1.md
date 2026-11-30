# Deployment (2.1)

Nothing has been pushed, released or published. Everything below is for you to run.

## Local (recommended)
* Windows: `setup.bat` once, then `run.bat` (API http://127.0.0.1:8000, UI http://localhost:3000, docs http://localhost:8000/docs), `stop.bat` to stop. `setup.ps1` is the PowerShell equivalent. `run.bat dev` uses the Next.js dev server.
* Linux/macOS: `./setup.sh`, `./run.sh`, `./stop.sh`.
* Ports: change with `API_PORT` / `WEB_PORT` (shell scripts) and set `NEXT_PUBLIC_API_URL` (rebuild required) plus `SMELL_LAB_CORS_ORIGINS` accordingly.

## Docker (CPU)
`docker compose up --build` builds `Dockerfile` (API) and `frontend/Dockerfile` (web). **Not built in the authoring sandbox.** The browser calls the API directly, so `NEXT_PUBLIC_API_URL` must be reachable from the browser.

## Hosting notes
* The API needs ~0.5 GB RAM (two model bundles ≈ 10 MB, the similarity index and odor-map CSV load lazily) and no GPU.
* The frontend is a standard Next.js app (`npm run build && npm run start`); it can be hosted on any Node host. It needs only the API URL.
* Before making a repository public: confirm data licensing (`docs/DATASET.md`), decide whether to ship `legacy/` and `data/raw/`, and review `LICENSE` (proposed MIT, code only).
