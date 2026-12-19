"""Dataset loading for the adaptation / change-detection / fusion pipelines.

Three dataset types are provided, all backed by explicit manifests (JSONL) so
that nothing is silently fabricated:

* :class:`ChangeDetectionDataset` — manifest rows ``{a, b, mask}``.
* :class:`FusionDataset` — manifest rows ``{optical, sar, label}``.
* :class:`VQADataset` — manifest rows ``{image, question, answer}``.

For CI and smoke testing, deterministic *synthetic* datasets are available via
:func:`make_synthetic_change_dataset` and :func:`make_synthetic_fusion_dataset`.
Synthetic data is clearly labelled in checkpoint provenance so a model trained
on it is never presented as a remote-sensing-validated model.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)


def _read_image(path: str) -> np.ndarray:
    """Read a GeoTIFF/PNG/JPEG into a float32 (C,H,W) array in [0,1]."""
    p = Path(path)
    if p.suffix.lower() in {".tif", ".tiff", ".gtiff"}:
        from app.geospatial.raster_loader import open_raster

        raster = open_raster(p)
        arr = raster.array.astype(np.float32)
    else:
        from PIL import Image

        with Image.open(p) as im:
            arr = np.asarray(im.convert("RGB"), dtype=np.float32).transpose(2, 0, 1)
    finite = np.isfinite(arr)
    if finite.any():
        lo, hi = np.percentile(arr[finite], (1, 99))
        if hi - lo > 1e-9:
            arr = np.clip((arr - lo) / (hi - lo), 0, 1)
    return np.nan_to_num(arr, nan=0.0)


class ChangeDetectionDataset:
    """Bi-temporal pairs with a binary change mask."""

    def __init__(self, manifest: str | Path, *, size: int | None = None,
                 limit: int | None = None) -> None:
        self.rows = _read_manifest(manifest, limit)
        self.size = size

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        row = self.rows[index]
        a = _read_image(row["a"])
        b = _read_image(row["b"])
        mask = _read_mask(row["mask"])
        if self.size:
            from app.geospatial.resampling import RasterData, resample_to_shape

            a = resample_to_shape(RasterData(a), self.size, self.size).raster.array
            b = resample_to_shape(RasterData(b), self.size, self.size).raster.array
            m = resample_to_shape(RasterData(mask[None]), self.size, self.size, "nearest").raster.array[0]
            mask = (m > 0.5).astype(np.float32)
        return {"image_a": a, "image_b": b, "mask": mask}


class FusionDataset:
    """Co-registered optical/SAR pairs with a segmentation label map."""

    def __init__(self, manifest: str | Path, *, size: int | None = None,
                 limit: int | None = None) -> None:
        self.rows = _read_manifest(manifest, limit)
        self.size = size

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        row = self.rows[index]
        optical = _read_image(row["optical"])
        sar = _read_image(row["sar"])
        label = _read_mask(row.get("label")) if row.get("label") else None
        return {"optical": optical, "sar": sar, "label": label}


class VQADataset:
    """Image-question-answer triples for VLM adaptation."""

    def __init__(self, manifest: str | Path, *, limit: int | None = None) -> None:
        self.rows = _read_manifest(manifest, limit)

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int):
        row = self.rows[index]
        return {"image": row["image"], "question": row["question"], "answer": row["answer"]}


def _read_manifest(path: str | Path, limit: int | None) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Manifest not found: {path}")
    rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def _read_mask(path: str) -> np.ndarray:
    p = Path(path)
    if p.suffix.lower() in {".tif", ".tiff", ".gtiff"}:
        from app.geospatial.raster_loader import open_raster

        arr = open_raster(p).array
        return (arr[0] if arr.ndim == 3 else arr).astype(np.float32)
    from PIL import Image

    with Image.open(p) as im:
        return np.asarray(im.convert("L"), dtype=np.float32) / 255.0


def split_manifest(rows: list[dict[str, Any]], val_fraction: float = 0.2,
                   seed: int = 42) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic train/val split (no test leakage)."""
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(rows))
    cut = max(1, int(len(rows) * (1 - val_fraction))) if len(rows) > 1 else len(rows)
    train_idx, val_idx = idx[:cut], idx[cut:]
    return [rows[i] for i in train_idx], [rows[i] for i in val_idx]


# --------------------------------------------------------------------------- #
# Synthetic datasets (explicitly labelled as synthetic)
# --------------------------------------------------------------------------- #

def make_synthetic_change_dataset(n: int = 64, size: int = 64, seed: int = 42) -> list[dict[str, Any]]:
    """Return in-memory synthetic (a, b, mask) triples for smoke testing.

    Images are textured noise; the change is a planted rectangular region. This
    is a *learning-signal sanity check*, not a remote-sensing benchmark.
    """
    rng = np.random.default_rng(seed)
    samples: list[dict[str, Any]] = []
    for _ in range(n):
        base = rng.random((3, size, size), dtype=np.float32)
        b = base.copy()
        mask = np.zeros((size, size), dtype=np.float32)
        if rng.random() < 0.5:
            h = int(rng.integers(size // 6, size // 3))
            w = int(rng.integers(size // 6, size // 3))
            top = int(rng.integers(0, size - h))
            left = int(rng.integers(0, size - w))
            b[:, top:top + h, left:left + w] += rng.uniform(0.3, 0.6)
            mask[top:top + h, left:left + w] = 1.0
        samples.append({"image_a": base, "image_b": np.clip(b, 0, 1), "mask": mask})
    return samples


def make_synthetic_fusion_dataset(n: int = 64, size: int = 64, num_classes: int = 6,
                                  seed: int = 42) -> list[dict[str, Any]]:
    """Return synthetic (optical, sar, label) triples for smoke testing."""
    rng = np.random.default_rng(seed)
    samples: list[dict[str, Any]] = []
    for _ in range(n):
        label = rng.integers(0, num_classes, size=(size, size)).astype(np.uint8)
        optical = rng.random((3, size, size), dtype=np.float32)
        sar = rng.random((1, size, size), dtype=np.float32)
        # Plant class-correlated signal so the model has something to learn.
        for c in range(num_classes):
            sel = label == c
            optical[:, sel] = np.clip(optical[:, sel] * 0.3 + c / num_classes, 0, 1)
            sar[:, sel] = np.clip(sar[:, sel] * 0.3 + (num_classes - c) / num_classes, 0, 1)
        samples.append({"optical": optical, "sar": sar, "label": label})
    return samples
