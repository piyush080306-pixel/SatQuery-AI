"""BigEarthNet.txt dataset loader.

BigEarthNet.txt (the *image-text* variant of BigEarthNet) provides Sentinel-2
patches paired with natural-language annotations, which makes it suitable for
remote-sensing vision-language adaptation.

Because distributions of the dataset differ in exact layout, this loader is
deliberately tolerant and documents its assumptions:

* **Annotation files** (``.jsonl`` / ``.csv`` / ``.tsv``) with columns for the
  image path and the text annotation are parsed directly.
* **Directory layouts** of the form ``<root>/<patch>/<patch>_B*.tif`` with an
  accompanying ``metadata.json`` (the classic BigEarthNet-S2 layout) are also
  supported: image-text pairs are synthesised from the multi-label class list
  present in the metadata, using the official BigEarthNet class names.

Optical-SAR association (BigEarthNet-S1 + BigEarthNet-S2) is performed by
matching the Sentinel-2 patch name to the Sentinel-1 patch name, which the
dataset defines on the same geographic grid.

Nothing is invented: if a required file/column is missing the loader raises.
"""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from app.core.logging import get_logger

logger = get_logger(__name__)

# Official BigEarthNet-19 class names.
BIGEARTHNET_CLASSES = [
    "Urban fabric", "Industrial or commercial units", "Arable land",
    "Permanent crops", "Pastures", "Complex cultivation patterns",
    "Land principally occupied by agriculture, with significant areas of natural vegetation",
    "Agro-forestry areas", "Broad-leaved forest", "Coniferous forest",
    "Mixed forest", "Natural grassland and sparsely vegetated areas",
    "Moors, heathland and sclerophyllous vegetation",
    "Transitional woodland, shrub", "Beaches, dunes, sands",
    "Inland wetlands", "Coastal wetlands", "Inland waters", "Marine waters",
]


@dataclass
class BigEarthNetSample:
    patch_id: str
    image_path: str | None
    text: str
    labels: list[str] = field(default_factory=list)
    sar_path: str | None = None
    geo: dict[str, Any] | None = None


def load_annotations(path: str | Path, *, limit: int | None = None) -> list[dict[str, Any]]:
    """Load a JSONL/CSV/TSV annotation file into row dicts."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"BigEarthNet annotation file not found: {path}")

    rows: list[dict[str, Any]] = []
    if path.suffix.lower() == ".jsonl":
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    rows.append(json.loads(line))
                if limit and len(rows) >= limit:
                    break
        return rows

    if path.suffix.lower() in {".csv", ".tsv"}:
        delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
        with open(path, encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh, delimiter=delimiter)
            for row in reader:
                rows.append(dict(row))
                if limit and len(rows) >= limit:
                    break
        return rows

    raise ValueError(f"Unsupported annotation format: {path.suffix}")


def _text_from_labels(labels: Iterable[str]) -> str:
    labels = list(labels)
    if not labels:
        return "A remote-sensing patch with no annotated land-cover classes."
    return "This Sentinel-2 patch contains the following land-cover classes: " + \
        ", ".join(labels) + "."


def load_samples(root: str | Path, *, limit: int | None = None) -> list[BigEarthNetSample]:
    """Load BigEarthNet.txt samples from a directory layout.

    Assumes ``<root>/<patch>/<patch>_B*.tif`` plus ``<root>/<patch>/metadata.json``.
    """
    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(f"BigEarthNet root not found: {root}")

    samples: list[BigEarthNetSample] = []
    for patch_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        meta_path = patch_dir / "metadata.json"
        bands = sorted(patch_dir.glob("*_B*.tif"))
        if not bands:
            continue
        labels: list[str] = []
        geo = None
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            labels = [l for l in (meta.get("labels") or []) if l in BIGEARTHNET_CLASSES]
            geo = meta.get("coordinates")
        samples.append(BigEarthNetSample(
            patch_id=patch_dir.name,
            image_path=str(bands[0]),
            text=_text_from_labels(labels),
            labels=labels,
            geo=geo,
        ))
        if limit and len(samples) >= limit:
            break
    return samples


def associate_optical_sar(samples: list[BigEarthNetSample],
                          sar_root: str | Path) -> list[BigEarthNetSample]:
    """Attach the matching Sentinel-1 patch to each Sentinel-2 sample."""
    sar_root = Path(sar_root)
    for sample in samples:
        candidate = sar_root / sample.patch_id
        if candidate.exists():
            sample.sar_path = str(candidate)
        else:
            logger.debug("sar_match_missing", patch=sample.patch_id)
    return samples


def to_vqa_records(samples: list[BigEarthNetSample]) -> list[dict[str, Any]]:
    """Convert samples into VQA training records (image/question/answer)."""
    records: list[dict[str, Any]] = []
    for s in samples:
        if not s.image_path:
            continue
        records.append({
            "image": s.image_path,
            "question": "List the land-cover classes present in this Sentinel-2 patch.",
            "answer": s.text,
            "labels": s.labels,
        })
    return records
