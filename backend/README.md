# SatQuery AI — Backend

Agentic vision-language backend for multimodal remote-sensing image analysis.
FastAPI + PyTorch, with real inference only: **unavailable models are reported
as `UNAVAILABLE`, never simulated, and confidence is never fabricated.**

This backend sits alongside the existing React console
(`../project/`) and serves it over `/api/v1`.

---

## Contents

- [Highlights](#highlights)
- [Architecture](#architecture)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Models & availability](#models--availability)
- [Datasets](#datasets)
- [Scripts](#scripts)
- [API](#api)
- [Testing](#testing)
- [Docker](#docker)
- [Database migrations](#database-migrations)
- [Honesty & limitations](#honesty--limitations)

---

## Highlights

- **Single-image VQA, captioning, text-grounded detection** via a remote-sensing
  vision-language model (default `MBZUAI/GeoChat-7B`).
- **Bi-temporal change detection** via a Siamese U-Net (real PyTorch inference).
- **Optical-SAR cross-modal fusion** via a dual-encoder cross-attention network.
- **Agentic controller** that analyses a natural-language query + images,
  classifies the task, plans a workflow and executes it, emitting an auditable
  execution trace (no chain-of-thought is stored).
- **Geospatial engine** (rasterio/GDAL, shapely/geopandas, pyproj) kept strictly
  separate from AI inference: validation, co-registration, resampling, tiling.
- **Evidence layer** that validates every model output and renders change maps.
- **Reporting** (JSON / Markdown / PDF) and **benchmark evaluation** harness.
- Runs with **zero external services** (SQLite + in-process background tasks);
  scales to **PostgreSQL/PostGIS + Redis/Celery**.

---

## Architecture

```
backend/
├─ app/
│  ├─ api/            # versioned REST routers (FastAPI)
│  ├─ agents/         # agentic controller: query analysis, planning, trace
│  ├─ core/           # config-adjacent primitives: logging, security, errors
│  ├─ database/       # SQLAlchemy models, repositories, schemas, session
│  ├─ evaluation/     # benchmark runner + task metrics
│  ├─ evidence/       # confidence estimation, evidence validation, change maps
│  ├─ geospatial/     # raster loading, validation, alignment, preprocessing
│  ├─ models/         # model registry + per-task adapters (VQA, change, fusion)
│  ├─ reports/        # report context + JSON/Markdown/PDF generators
│  ├─ services/       # analysis, upload, storage, history services
│  ├─ training/       # datasets, augmentation, fine-tuning, checkpoints
│  ├─ workers/        # Celery app + in-process background fallback
│  ├─ config.py       # pydantic-settings configuration
│  └─ main.py         # application factory + lifespan
├─ alembic/           # database migrations
├─ scripts/           # download / prepare / train / evaluate / smoke-test CLIs
├─ tests/             # pytest suite (unit + slow real-inference tests)
├─ checkpoints/       # model weights (git-ignored)
├─ datasets/          # dataset manifests + images (git-ignored)
└─ storage/           # uploads, processed tiles, results, reports (git-ignored)
```

Every workflow follows the same shape:

```
load image(s) → validate → preprocess → run model(s) → validate evidence
              → integrate result → persist analysis + execution trace
```

Both the direct REST endpoints and the agentic controller call the same
services, so behaviour is identical regardless of entry point.

---

## Quick start

Requires **Python 3.11/3.12**. From the repository root:

```powershell
# 1. Create and activate a virtual environment
python -m venv backend-venv
.\backend-venv\Scripts\Activate.ps1        # Windows PowerShell
# source backend-venv/bin/activate          # macOS / Linux

# 2. Install dependencies
pip install -r "SatQuery AI/backend/requirements.txt"

# 3. (optional) create a local .env
Copy-Item "SatQuery AI/backend/.env.example" "SatQuery AI/backend/.env"

# 4. Generate synthetic dev data + tiny checkpoints (offline, fast)
cd "SatQuery AI/backend"
..\backend-venv\Scripts\python.exe scripts\smoke_test.py

# 5. Run the API
..\backend-venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Open <http://localhost:8000/docs> for the interactive OpenAPI docs.

> The default database is SQLite (`storage/satquery.db`), created automatically
> on startup. No Postgres, Redis or GPU is required to boot and exercise the API.
> VLM tasks will report `UNAVAILABLE` until a checkpoint is downloaded.

---

## Configuration

All settings are environment-driven (see `app/config.py` and `.env.example`).
Key options:

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | SQLite in `storage/` | `postgresql+psycopg2://...` for production |
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker; in-process fallback if down |
| `SECRET_KEY` | dev placeholder | JWT signing — **change in production** |
| `ALLOW_ANONYMOUS` | `true` | single-tenant console maps no-token → `anonymous` |
| `MODEL_DEVICE` | `auto` | `auto` \| `cpu` \| `cuda` \| `mps` |
| `ALLOW_MODEL_DOWNLOAD` | `false` | allow HF weight download on first use |
| `VQA_MODEL_ID` | `MBZUAI/GeoChat-7B` | VQA/captioning/grounding backbone |
| `CHANGE_DETECTION_CHECKPOINT` | `checkpoints/change_detection/siamese_unet.pt` | trained Siamese U-Net |
| `OPTICAL_SAR_CHECKPOINT` | `checkpoints/optical_sar/fusion_net.pt` | trained fusion net |

---

## Models & availability

| Registry name | Task | Type | Weights source | License |
| --- | --- | --- | --- | --- |
| `GeoChat-VLM` | `SINGLE_IMAGE_VQA` | RS vision-language | HF `MBZUAI/GeoChat-7B` | see model card (research use) |
| `RS-Captioner` | `IMAGE_CAPTIONING` | RS vision-language | HF `MBZUAI/GeoChat-7B` | see model card (research use) |
| `GeoChat-Grounding` | `TEXT_GROUNDED_DETECTION` | RS vision-language | HF `MBZUAI/GeoChat-7B` | see model card (research use) |
| `Siamese-U-Net` | `BI_TEMPORAL_CHANGE` | segmentation | trained locally (`scripts/train_models.py`) | project-internal |
| `ChangeFormer` | `BI_TEMPORAL_CHANGE` | transformer CD | trained locally (optional) | project-internal |
| `DualEncoder-FusionNet` | `OPTICAL_SAR_FUSION` | dual-encoder fusion | trained locally (`scripts/train_models.py`) | project-internal |

Availability is computed at request time from the dependency + checkpoint
presence. `GET /api/v1/models/status` reports the full matrix. A model with no
checkpoint (or no PyTorch/transformers) is `UNAVAILABLE`; the corresponding
analysis returns `status = "UNAVAILABLE"` with a reason — never a fabricated
answer or confidence.

**Confidence policy.** Confidence is only reported when the model exposes a
genuine quantity: fusion reports the mean per-pixel max softmax probability;
autoregressive VLMs and the pixel-level change model report `null` with an
explicit `confidence_basis` explaining why.

---

## Datasets

The evaluator reads JSONL manifests from `DATASET_DIR` (default `datasets/`):

| Dataset | Task | Manifest | Schema |
| --- | --- | --- | --- |
| `synthetic_dev` | change detection | `synthetic_dev/val.jsonl` | `{a, b, mask}` |
| `levir_cd` | change detection | `levir_cd/val.jsonl` | `{a, b, mask}` |
| `cdvqa` | change VQA | `cdvqa/val.jsonl` | `{a, b, mask}` / `{image, question, answer}` |
| `bigearthnet_txt` | captioning | `bigearthnet_txt/val.jsonl` | `{image, references: [...]}` |
| `vrsbench` | VQA/caption/grounding | `vrsbench/val.jsonl` | `{image, question, answer, references?}` |
| `rsvqa` | VQA | `rsvqa/val.jsonl` | `{image, question, answer, references?}` |

LEVIR-CD is available locally when its extracted `train/A`, `train/B`,
`train/label` (and corresponding `val`/`test`) folders are present. Generate
the three manifests without changing synthetic data:

```powershell
python scripts\prepare_datasets.py --no-synthetic --levir-cd
python scripts\train_models.py --model change_detection --manifest datasets\levir_cd\train.jsonl --epochs 10 --batch-size 4 --patch-size 128 --out checkpoints\change_detection\siamese_unet_levir_v2.pt
python scripts\evaluate_models.py --dataset levir_cd --model Siamese-U-Net --split val --threshold 0.75
python scripts\evaluate_models.py --dataset levir_cd --model Siamese-U-Net --split test --threshold 0.75
```

The test split is for final reporting only; do not tune against it. The current
CPU-trained checkpoint is a local research candidate, not a production-ready
model. Its held-out LEVIR-CD test F1 is about **0.377** at the validation-tuned
threshold of `0.75`; this is limited performance and should not be presented as
reliable operational change detection. Training/evaluation assets and weights
are excluded by `.gitignore`; retain them locally and check the dataset terms
before redistribution.

Other official benchmarks are **not** bundled. `scripts/prepare_datasets.py`
creates their directory layout and a README per dataset with source URL,
license and schema; missing manifests make the evaluator return `UNAVAILABLE`.

---

## Scripts

Run from the `backend/` directory with the venv Python:

```powershell
# Download real HF VLM weights (only with --yes; reports status otherwise)
python scripts\download_models.py --list
python scripts\download_models.py --task vqa --yes

# Create synthetic dev data + official dataset layout/READMEs
python scripts\prepare_datasets.py --n 64 --size 64

# Train local models (synthetic by default; pass --manifest for real data)
python scripts\train_models.py --model change_detection --epochs 5
python scripts\train_models.py --model fusion --epochs 5
python scripts\train_models.py --model change_detection --manifest datasets\levir_cd\train.jsonl
python scripts\train_models.py --model vlm --manifest datasets\vrsbench\train.jsonl

# Evaluate
python scripts\evaluate_models.py --list
python scripts\evaluate_models.py --dataset synthetic_dev --model Siamese-U-Net

# Full offline end-to-end check (trains tiny synthetic checkpoints)
python scripts\smoke_test.py
```

Checkpoints carry provenance (`*.meta.json`) recording architecture, dataset,
hyper-parameters, metrics, framework version and a SHA-256. Checkpoints trained
on synthetic data are explicitly labelled `synthetic_dev`/`synthetic_fusion`.

---

## API

All routes are under `/api/v1`. Interactive docs at `/docs`.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | DB, Redis, device and model availability |
| `POST` | `/auth/register` | create a user |
| `POST` | `/auth/login` | obtain a JWT |
| `GET` | `/auth/me` | current principal (`/me/strict` requires a token) |
| `POST` | `/images/upload` | upload a GeoTIFF (PNG/JPEG in benchmark mode) |
| `POST` | `/images/upload-pair` | upload a pair + compatibility report |
| `GET`/`DELETE` | `/images`, `/images/{id}` | list / fetch / delete images |
| `POST` | `/analyze/vqa` | visual question answering |
| `POST` | `/analyze/caption` | image captioning |
| `POST` | `/analyze/grounding` | text-grounded detection |
| `POST` | `/analyze/change-detection` | bi-temporal change detection |
| `POST` | `/analyze/optical-sar` | optical-SAR fusion |
| `POST` | `/agent/query` | agentic controller (sync or `background: true`) |
| `GET` | `/executions/{id}` | job/execution status |
| `GET` | `/executions/{id}/trace` | observable execution trace |
| `GET` | `/models`, `/models/status`, `/models/{id}` | registry + availability |
| `POST` | `/models/{id}/load`, `/models/{id}/unload` | manage loaded weights |
| `GET` | `/history`, `/history/{id}` | analysis history |
| `POST` | `/reports/generate`, `GET /reports/{id}` | report generation/download |
| `GET` | `/evaluation/datasets`, `POST /evaluation/run`, `GET /evaluation/results` | benchmarks |

Errors use a consistent envelope: `{"error": {"code", "message", "details"}}`.

---

## Testing

```powershell
cd "SatQuery AI/backend"
..\backend-venv\Scripts\python.exe -m pytest              # full suite
..\backend-venv\Scripts\python.exe -m pytest -m "not slow" # fast subset
```

- Tests use a temporary SQLite DB, temp storage/checkpoint dirs,
  `ALLOW_MODEL_DOWNLOAD=false`, `RATE_LIMIT_ENABLED=false`, `MODEL_DEVICE=cpu`.
- `@pytest.mark.slow` tests train tiny **real** checkpoints on synthetic data and
  run real inference end-to-end.
- VQA/captioning/grounding tests assert the honest `UNAVAILABLE` behaviour.

---

## Docker

```powershell
cd "SatQuery AI/backend"
docker compose up --build
```

Brings up PostgreSQL+PostGIS, Redis, the API (`:8000`) and a Celery worker. The
API still degrades gracefully without Redis (in-process background tasks).

---

## Database migrations

```powershell
cd "SatQuery AI/backend"
..\backend-venv\Scripts\python.exe -m alembic upgrade head
..\backend-venv\Scripts\python.exe -m alembic revision --autogenerate -m "message"
```

Alembic reads `DATABASE_URL` from application settings, and an initial schema
migration is included. For local development, `init_db()` also creates tables on
startup.

---

## Honesty & limitations

- **Real inference only.** No hard-coded predictions, no simulated execution, no
  fabricated confidence. Missing models/checkpoints are surfaced as
  `UNAVAILABLE` with a machine-readable reason.
- **VLM tasks need a checkpoint + realistically a GPU.** The 7B GeoChat
  checkpoint is large; on CPU-only machines VQA/captioning/grounding will report
  `UNAVAILABLE` until weights are prepared.
- **Change detection & fusion require trained checkpoints.** `scripts/smoke_test.py`
  trains *synthetic-dev* checkpoints purely to validate the pipeline; they are
  **not** remote-sensing-validated models and are labelled as such.
- **Caption metrics** (BLEU/METEOR/CIDEr) require optional libraries
  (`nltk`, `pycocoevalcap`); when absent the metric is `null`, never faked.
- **Semantic change classification** is not produced by the pixel-level change
  model; requests for it are answered explicitly.
- **Benchmarks** are reported only when the official manifest is present; the
  synthetic split is marked `official_split: false`.

---

## Relationship to the frontend

The React console lives at `../project/`. Point it at this backend
(`http://localhost:8000`) — CORS origins are configured via `CORS_ORIGINS`.
