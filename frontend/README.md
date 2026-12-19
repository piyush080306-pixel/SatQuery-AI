# SatQuery AI — Frontend

A production-grade operator console for the **SatQuery AI** agentic remote-sensing
platform. Built with **React 19 + Vite + TypeScript (strict)**, **Tailwind CSS v4**,
**Leaflet / React-Leaflet**, **Zustand**, **TanStack React Query v5**, **Recharts**
and **Framer Motion**.

The design language is *Tactical Deep-Space & Precision Geospatial*: an obsidian
(`#0a0f1d`) command surface, glassmorphic bento panels, cyan (`#00f2fe`) signal
accents, amber (`#ffb703`) advisories and emerald (`#10b981`) confirmations.

---

## Screens

| Route | Screen | Purpose |
| --- | --- | --- |
| `/console` | **Agentic Command Console** | Ingest observations, compose a natural-language query, run the agentic controller, inspect the grounded answer, evidence and animated execution trace. |
| `/workspace/change-detection` | **Dual-Observation & Change Detection Studio** | Synchronized split-pane / curtain-wipe comparison of two observations, change-probability heatmap overlay, optical–SAR fusion. |
| `/models` | **Model Registry & Telemetry** | Checkpoint provenance, availability states, device placement, runtime inference counters, lazy load/unload. |
| `/evaluation` | **Benchmark Evaluation Hub** | Official dataset catalogue, benchmark runner, persisted metric matrix and charts. |
| `/history` | **Analysis History & Reports** | Persisted analyses, execution traces, PDF/JSON report generation and download. |

---

## Running

Prerequisites: **Node 20+** and a running SatQuery AI backend (FastAPI).

```bash
# from this directory (SatQuery AI/frontend)
npm install

# configure the backend root (defaults to http://localhost:8000/api/v1)
cp .env.example .env

npm run dev        # dev server on http://localhost:5173
npm run typecheck  # tsc --noEmit
npm run build      # strict typecheck + production bundle into dist/
npm run preview    # serve the production build on http://localhost:4173
```

Start the backend from `SatQuery AI/backend`:

```bash
..\backend-venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The frontend talks to the versioned API root configured by `VITE_API_BASE_URL`.
CORS is already permitted for the dev origin by the backend.

The dev server binds `5173` with `strictPort: true`, so it fails loudly instead of
silently drifting to another port. Make sure nothing else (e.g. the legacy
`project/` app) is already holding `5173` before starting.

---

## Architecture

```
src/
  components/
    common/     Badge, Button, Panel, StatCard, Notice, Feedback (spinners/empty/error)
    layout/     Sidebar, TopBar, AppLayout
    map/        RasterMap (Leaflet CRS.Simple), RasterFrame, WipeCompare
    console/    Dropzone, ImageLibrary, QueryBuilder, ExecutionTrace,
                EvidencePane, ConfidenceMeter, ResultPanel
    models/     DeviceTelemetry, ModelRegistryTable
    evaluation/ DatasetCard, MetricsChart, MetricsTable
    reports/    ReportViewer
  hooks/        React Query hooks + queryKeys + useImageProbe
  services/     api.ts (axios client, URL builders), endpoints.ts (typed routes)
  store/        consoleStore, uiStore (Zustand)
  types/        api.ts (TS mirrors of backend Pydantic schemas)
  utils/        cn, format, status
  pages/        the five screens + NotFound
```

- **All route knowledge lives in `services/endpoints.ts`** — components never build
  URLs by hand.
- **Server state** (models, history, evaluation, images) is owned by React Query;
  **session state** (staged observations, active image, last result) by Zustand.
- **Geospatial canvas** renders the *real* uploaded pixels via the backend
  `GET /images/{id}/preview` endpoint, in a `CRS.Simple` pixel space — no external
  tile server, no fabricated imagery.

---

## Honest-by-design status

SatQuery AI performs **real inference only**. It never fabricates predictions,
confidence values or imagery. The interface reflects the backend truth rather than
masking it:

- **`UNAVAILABLE`** — a required specialist model or checkpoint is not deployed.
  The affected workflow returns no answer and no confidence; the UI shows an amber
  advisory explaining that nothing was simulated.
- **`FAILED`** — the pipeline raised an error; the error is surfaced verbatim.
- **Confidence** — displayed only when the backend reports a genuine calibrated
  value. VQA/VLM and pixel-level change models report `null`, rendered as
  *"not reported"* rather than a made-up number.
- **Model availability** distinguishes **Ready** (loaded in memory), **Offline**
  (checkpoint present, lazy-loads on use) and **Unavailable** (no usable
  checkpoint).
- **Benchmarks** evaluate official splits only; absent manifests report
  `UNAVAILABLE` and contribute no metric values.

Evidence artifacts referenced by `evidence[].artifact_path` are streamed through
the backend's read-only `GET /artifacts?path=…` endpoint (the API returns
`artifact_url: null`), so no local filesystem path is ever exposed to the browser.

---

## Backend API used

`GET /health` · `GET/POST/DELETE /images*` · `GET /images/{id}/preview` ·
`POST /analyze/{vqa,caption,grounding,change-detection,optical-sar}` ·
`POST /agent/query` · `GET /executions/{id}[/trace]` · `GET /models[/status]` ·
`POST /models/{name}/{load,unload}` · `GET/POST /evaluation/*` · `GET /history/*` ·
`POST /reports/generate` · `GET /reports/{id}` · `GET /artifacts`.
