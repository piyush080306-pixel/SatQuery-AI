"""Benchmark evaluation runner.

Runs a model against a dataset manifest and records real, machine-readable
metrics. Supported datasets are declared in :data:`BENCHMARK_DATASETS`; each
entry maps to a manifest path under ``DATASET_DIR``. If a dataset is not
present the runner reports ``status: UNAVAILABLE`` — it never fabricates
results and never evaluates on the test split for model selection.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from app.config import settings
from app.core.logging import get_logger
from app.evaluation import change_metrics, fusion_metrics, grounding_metrics, vqa_metrics
from app.models.registry import get_registry

logger = get_logger(__name__)


@dataclass
class BenchmarkDataset:
    name: str
    task: str
    manifest: str
    description: str
    official_split: bool = True
    metrics: list[str] = field(default_factory=list)


BENCHMARK_DATASETS: dict[str, BenchmarkDataset] = {
    "bigearthnet_txt": BenchmarkDataset(
        "bigearthnet_txt", "IMAGE_CAPTIONING",
        "bigearthnet_txt/val.jsonl",
        "BigEarthNet.txt image-text adaptation benchmark (BLEU/METEOR/CIDEr).",
        metrics=["bleu_4", "meteor", "cider"],
    ),
    "vrsbench": BenchmarkDataset(
        "vrsbench", "SINGLE_IMAGE_VQA", "vrsbench/val.jsonl",
        "VRSBench: captioning, grounding and VQA.",
        metrics=["accuracy"],
    ),
    "rsvqa": BenchmarkDataset(
        "rsvqa", "SINGLE_IMAGE_VQA", "rsvqa/val.jsonl",
        "RSVQA: object presence, counting and spatial reasoning.",
        metrics=["accuracy"],
    ),
    "cdvqa": BenchmarkDataset(
        "cdvqa", "BI_TEMPORAL_CHANGE", "cdvqa/val.jsonl",
        "CDVQA: change-based VQA and temporal understanding.",
        metrics=["accuracy"],
    ),
    "levir_cd": BenchmarkDataset(
        "levir_cd", "BI_TEMPORAL_CHANGE", "levir_cd/val.jsonl",
        "LEVIR-CD style bi-temporal change detection (precision/recall/F1/IoU/OA).",
        metrics=["precision", "recall", "f1", "iou", "overall_accuracy"],
    ),
    "synthetic_dev": BenchmarkDataset(
        "synthetic_dev", "BI_TEMPORAL_CHANGE", "synthetic_dev/val.jsonl",
        "Synthetic development split used to sanity-check the pipeline. "
        "Results here are NOT a remote-sensing benchmark.",
        official_split=False,
    ),
}


def list_datasets() -> list[dict[str, Any]]:
    out = []
    for ds in BENCHMARK_DATASETS.values():
        path = Path(settings.DATASET_DIR) / ds.manifest
        out.append({
            "name": ds.name, "task": ds.task, "description": ds.description,
            "manifest": ds.manifest, "present": path.exists(),
            "official_split": ds.official_split, "metrics": ds.metrics,
        })
    return out


def run_evaluation(dataset_name: str, model_name: str, *,
                   split: str = "val", limit: int | None = None,
                   threshold: float | None = None) -> dict[str, Any]:
    """Evaluate ``model_name`` on ``dataset_name``; returns a result dict."""
    ds = BENCHMARK_DATASETS.get(dataset_name)
    if ds is None:
        return {"status": "UNAVAILABLE", "reason": f"unknown dataset '{dataset_name}'",
                "dataset": dataset_name, "model": model_name}

    manifest = Path(settings.DATASET_DIR) / ds.manifest
    if split != "val":
        manifest = manifest.with_name(f"{split}.jsonl")
    registry = get_registry()
    model = registry.get(model_name)

    if model is None:
        return {"status": "UNAVAILABLE", "reason": f"unknown model '{model_name}'",
                "dataset": dataset_name, "model": model_name}

    if not model.is_available():
        return {
            "status": "UNAVAILABLE",
            "reason": f"model '{model_name}' is not available ({model.load_error or 'no checkpoint'})",
            "dataset": dataset_name, "model": model_name,
        }

    if not manifest.exists():
        return {
            "status": "UNAVAILABLE",
            "reason": (
                f"dataset manifest not found at {manifest}. Populate {settings.DATASET_DIR} "
                "with the official benchmark split (see scripts/prepare_datasets.py)."
            ),
            "dataset": dataset_name, "model": model_name,
        }

    rows = _read_jsonl(manifest, limit)
    effective_threshold = (
        settings.DEFAULT_CHANGE_THRESHOLD if threshold is None else threshold
    )
    if ds.task == "BI_TEMPORAL_CHANGE":
        metrics = _eval_change(model, rows, threshold=effective_threshold)
    elif ds.task in {"SINGLE_IMAGE_VQA", "IMAGE_CAPTIONING"}:
        metrics = _eval_vlm(model, rows, ds.task)
    else:
        metrics = {"error": f"no evaluator for task {ds.task}"}

    result = {
        "status": "COMPLETED",
        "dataset": dataset_name,
        "model": model_name,
        "split": split,
        "official_split": ds.official_split,
        "num_samples": len(rows),
        "metrics": metrics,
        "checkpoint": model.metadata.checkpoint_path,
        "model_version": model.metadata.version,
        **({"threshold": effective_threshold} if ds.task == "BI_TEMPORAL_CHANGE" else {}),
    }
    _save_report(dataset_name, model_name, split, result)
    return result


def _read_jsonl(path: Path, limit: int | None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def _eval_change(model, rows: list[dict[str, Any]], *,
                 threshold: float | None = None) -> dict[str, Any]:
    from app.training.dataset_loader import _read_image, _read_mask

    preds, targets = [], []
    patch_size = (model.metadata.provenance or {}).get("training", {}).get("patch_size")
    threshold = settings.DEFAULT_CHANGE_THRESHOLD if threshold is None else threshold
    for row in rows:
        try:
            a = _read_image(row["a"])
            b = _read_image(row["b"])
            mask = (_read_mask(row["mask"]) > 0.5).astype(np.uint8)
            if patch_size:
                from app.geospatial.resampling import RasterData, resample_to_shape

                a = resample_to_shape(RasterData(a), int(patch_size), int(patch_size)).raster.array
                b = resample_to_shape(RasterData(b), int(patch_size), int(patch_size)).raster.array
                mask = (
                    resample_to_shape(
                        RasterData(mask[None]), int(patch_size), int(patch_size), "nearest"
                    ).raster.array[0] > 0.5
                ).astype(np.uint8)
            out = model.predict({"image_a": a, "image_b": b, "threshold": threshold})
            if out.status != "COMPLETED":
                continue
            preds.append(out.data["change_mask"])
            targets.append(mask)
        except Exception as exc:
            logger.warning("change_eval_sample_failed", error=str(exc))
    if not preds:
        return {"error": "no samples could be evaluated"}
    return change_metrics.change_metrics(np.stack(preds), np.stack(targets))


def _eval_vlm(model, rows: list[dict[str, Any]], task: str) -> dict[str, Any]:
    from app.training.dataset_loader import _read_image

    predictions, references = [], []
    for row in rows:
        try:
            image = _read_image(row["image"])
            if task == "IMAGE_CAPTIONING":
                out = model.predict({"image": _to_uint8(image), "detailed": False})
                predictions.append(out.data.get("caption", ""))
            else:
                out = model.predict({"image": _to_uint8(image), "question": row["question"]})
                predictions.append(out.data.get("answer", ""))
            references.append(row.get("references") or [row.get("answer", "")])
        except Exception as exc:
            logger.warning("vlm_eval_sample_failed", error=str(exc))
    if not predictions:
        return {"error": "no samples could be evaluated"}
    if task == "IMAGE_CAPTIONING":
        from app.evaluation.caption_metrics import caption_metrics

        return caption_metrics(references, predictions)
    return vqa_metrics.vqa_metrics(predictions, references)


def _to_uint8(arr: np.ndarray) -> np.ndarray:
    a = np.clip(arr, 0, 1) if arr.max() <= 1.0 else np.clip(arr, 0, 255)
    if a.shape[0] in (1, 3) and a.shape[0] < a.shape[-1]:
        a = np.transpose(a, (1, 2, 0))
    if a.shape[-1] == 1:
        a = np.repeat(a, 3, axis=-1)
    return (a * (255 if a.max() <= 1.0 else 1)).astype(np.uint8)


def _save_report(dataset: str, model: str, split: str, result: dict[str, Any]) -> None:
    reports_dir = Path(settings.RESULTS_DIR) / "evaluation"
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = reports_dir / f"{dataset}__{model}__{split}.json"
    path.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    logger.info("evaluation_report_saved", path=str(path))
