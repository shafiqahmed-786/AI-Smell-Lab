# Architecture 2.1

```mermaid
flowchart TB
  subgraph Browser
    UI["Next.js App Router · React · TypeScript · Tailwind\n11 routes · custom SVG/canvas charts · day/night themes"]
  end
  UI -- "REST /api/v1 (JSON, multipart upload)" --> API
  subgraph Backend["Python backend"]
    API["FastAPI app (api/main.py)\nor stdlib fallback server"] --> SVC["api/services.py\nvalidation · singletons · JSON-safe results"]
    SVC --> MOL["smell_lab.molecular\nSmellPredictor · SimilarityIndex · batch · mixture · explain"]
    SVC --> EN["smell_lab.enose\nsimulator v2 · NoseModel · abstention"]
    SVC --> HW["smell_lab.hardware\nprotocol · recorder · readiness gate"]
    MOL --> ART[("models/ · artifacts/ · data/")]
    EN --> ART
    SVC --> HIS[("runs/history.jsonl")]
  end
  LEG["Streamlit UI (legacy, optional)"] -.-> MOL
```

* **Frontend never touches models or data files.** It renders what `/api/v1` returns; no prediction logic exists in JavaScript. `lib/api.ts` is the only network module (typed, timeouts, cancellation, structured errors).
* **One service layer, two HTTP front-ends.** FastAPI and the stdlib server both call `api/services.py`, so behaviour cannot drift between them.
* **Models load once.** `warm_up()` runs at start-up (FastAPI lifespan / server start); request handlers reuse singletons.
* **Sensor simulation vs hardware.** The 8-channel simulator and the BME688 four-step heater sweep stay separate representations end to end (API fields, UI explanation, readiness gate).
* **Legacy.** `app.py` + `smell_lab/ui` (Streamlit) still run: `pip install -r requirements-legacy-ui.txt && streamlit run app.py`. v1 is preserved in `legacy/`.

## Frontend structure
```
frontend/app/<route>/page.tsx      11 pages (client components; data via hooks/useAsync + lib/api)
frontend/app/layout.tsx            root layout: inline theme script, providers, AppShell
frontend/components/{layout,ui,charts,molecules,shared,theme}
frontend/lib                       api, types, validation (zod), formatting, layout (force graph), nav
frontend/providers                 ThemeProvider (light default), ToastProvider
frontend/harness                   offline esbuild+Tailwind build used for browser verification (not the production build)
frontend/tests                     unit (node:test) and e2e (Playwright)
```
