# Model dependencies

The backend is built so that **missing ML dependencies or checkpoints never
crash the service and are never faked**. Every specialist model is registered
behind a common interface and reports its true availability at request time.

This document lists what each capability needs and what happens when a
dependency is absent.

## Runtime strategy

- Heavy packages (`torch`, `torchvision`, `transformers`, `peft`, `datasets`,
  `opencv-python-headless`) are listed in `requirements.txt` but imported
  **lazily** by the adapters that need them.
- If an import fails, the adapter records the error and reports the model as
  `UNAVAILABLE` with a human-readable reason. The API returns a structured
  `UNAVAILABLE` result — it never simulates execution.
- If a package is present but the **trained checkpoint is missing**, the model
  is also `UNAVAILABLE` (see `app/models/registry.py`).
- `ALLOW_MODEL_DOWNLOAD` (default `false`) gates on-demand Hugging Face
  downloads. Use `scripts/download_models.py --yes` to fetch weights explicitly.

## Capability matrix

| Capability | Registry model(s) | Python dependency | Weights source | Without it |
| --- | --- | --- | --- | --- |
| Single-image VQA | `GeoChat-VLM` | `torch`, `transformers`, `Pillow` | HF `MBZUAI/GeoChat-7B` | `UNAVAILABLE` |
| Image captioning | `RS-Captioner` | `torch`, `transformers` | HF `MBZUAI/GeoChat-7B` | `UNAVAILABLE` |
| Text-grounded detection | `GeoChat-Grounding` | `torch`, `transformers` | HF `MBZUAI/GeoChat-7B` | `UNAVAILABLE` |
| Bi-temporal change detection | `Siamese-U-Net` | `torch`, `torchvision`, `opencv-python-headless` | trained locally (`scripts/train_models.py`) | `UNAVAILABLE` |
| Bi-temporal change (alt.) | `ChangeFormer` | `torch` + operator-supplied `changeformer_impl` | operator-supplied | `UNAVAILABLE` |
| Optical-SAR fusion | `DualEncoder-FusionNet` | `torch`, `torchvision` | trained locally (`scripts/train_models.py`) | `UNAVAILABLE` |
| Raster / geospatial | — (engine) | `rasterio`, `GDAL`, `shapely`, `pyproj`, `geopandas` | system + wheels | geospatial steps error clearly |
| Reporting | — | `matplotlib`, `reportlab`, `Pillow` | — | PDF reports `UNAVAILABLE` |
| Caption metrics | — (evaluation) | optional `nltk`, `pycocoevalcap` | — | metric reported as `null` |
| Background jobs | — | `celery`, `redis` | — | in-process `ThreadPoolExecutor` fallback |

## Confidence policy

Confidence is only reported when a model exposes a **genuine** quantity:

- **Optical-SAR fusion** — mean per-pixel max softmax probability (a real
  calibrated quantity from the fusion head).
- **Autoregressive VLMs** (VQA / captioning / grounding) — `null`, because token
  likelihood is not a calibrated confidence for the generated text.
- **Siamese U-Net** — `null`; the model emits a per-pixel probability map and
  deliberately reports no aggregate scalar. The service passes the model's own
  `confidence`/`confidence_basis` through unchanged.

## Model licensing

| Model | License / terms |
| --- | --- |
| `MBZUAI/GeoChat-7B` | See the model card on Hugging Face (research use). Verify before redistribution. |
| `Siamese-U-Net`, `DualEncoder-FusionNet` | Project-internal, trained by this repository. |
| `ChangeFormer` | Upstream ChangeFormer license (not bundled). |

> Nothing in this repository bundles pretrained weights. Downloaded weights are
> pretrained/adapted weights and are clearly recorded as such in provenance.

### Optional ChangeFormer implementation contract

The optional `changeformer_impl` Python module must expose
`build_changeformer(**architecture) -> torch.nn.Module`. The module is called
with the checkpoint's `meta.architecture` fields, takes `(image_a, image_b)`
as float tensors shaped `(B, C, H, W)`, and returns single-channel **logits**
as `(B, 1, H, W)` (or `(B, H, W)`). A mapping may instead return logits under
`change_logits` or `logits`. Keep the module importable on the backend's
`PYTHONPATH`, install its dependencies, and place a compatible checkpoint at
`checkpoints/change_detection/changeformer.pt`. Inference resizes logits back
to the input grid, applies sigmoid and the configured threshold. Device
placement follows `MODEL_DEVICE`; `auto` selects CPU when no supported
accelerator is present.

### Checkpoint quality labels

An available checkpoint means its files and runtime dependencies are present;
it does not certify accuracy. Checkpoints whose recorded dataset starts with
`synthetic` are marked `EXPERIMENTAL_SYNTHETIC` in registry provenance and the
model screen warns that they are not validated on real imagery. Other local
checkpoints remain `UNVERIFIED` until evaluated on an independent, relevant
validation set.
