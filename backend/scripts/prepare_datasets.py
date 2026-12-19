"""Prepare benchmark and development datasets.

Two kinds of data are handled:

* **Synthetic development data** — generated deterministically and written to
  ``datasets/synthetic_dev`` (change detection) and ``datasets/synthetic_fusion``
  (optical/SAR fusion). Every generated file is labelled ``synthetic`` in the
  manifests so nothing can be mistaken for a real benchmark.
* **Official benchmarks** — LEVIR-CD, BigEarthNet.txt, VRSBench, RSVQA, CDVQA.
  These are **not** downloaded here (licences and size); instead this script
  creates the expected directory layout and writes a README describing how to
  obtain each dataset and the exact JSONL manifest schema the evaluator expects.

Nothing is fabricated: if an official dataset is absent, the evaluation API
reports it as UNAVAILABLE rather than inventing numbers.

Usage::

    python scripts/prepare_datasets.py                 # synthetic + layout
    python scripts/prepare_datasets.py --n 128 --size 96
    python scripts/prepare_datasets.py --no-synthetic
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

import _common  # noqa: F401  (adds backend root to sys.path)
from _common import banner, info, kv, ok, section

from app.config import settings
from app.training.dataset_loader import (
    make_synthetic_change_dataset,
    make_synthetic_fusion_dataset,
)


# --------------------------------------------------------------------------- #
# Synthetic writers
# --------------------------------------------------------------------------- #

def _write_png_rgb(path: Path, arr: np.ndarray) -> None:
    from PIL import Image

    a = np.asarray(arr, dtype=np.float32)
    if a.shape[0] in (1, 3, 4) and a.ndim == 3 and a.shape[0] < a.shape[-1]:
        a = np.transpose(a, (1, 2, 0))
    if a.ndim == 2:
        a = np.repeat(a[:, :, None], 3, axis=2)
    if a.shape[-1] == 1:
        a = np.repeat(a, 3, axis=2)
    a = np.clip(a, 0.0, 1.0) if a.max() <= 1.0 else np.clip(a, 0, 255)
    Image.fromarray((a * 255).astype(np.uint8)).save(path)


def _write_png_mask(path: Path, mask: np.ndarray) -> None:
    from PIL import Image

    m = (np.asarray(mask) > 0.5).astype(np.uint8) * 255
    Image.fromarray(m, mode="L").save(path)


def _write_label_tif(path: Path, label: np.ndarray) -> None:
    import rasterio

    arr = np.asarray(label).astype(np.uint8)
    with rasterio.open(
        path, "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1],
        count=1, dtype="uint8", compress="lzw",
    ) as dst:
        dst.write(arr, 1)


def write_synthetic_change_dataset(root: str | Path, *, n: int = 64, size: int = 64,
                                   seed: int = 42, split: str = "val") -> Path:
    """Materialise a synthetic bi-temporal change dataset + manifest."""
    root = Path(root)
    out = root / "synthetic_dev"
    img_dir = out / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    samples = make_synthetic_change_dataset(n=n, size=size, seed=seed)
    rows: list[dict[str, Any]] = []
    for i, s in enumerate(samples):
        a_path = img_dir / f"{i:05d}_a.png"
        b_path = img_dir / f"{i:05d}_b.png"
        m_path = img_dir / f"{i:05d}_mask.png"
        _write_png_rgb(a_path, s["image_a"])
        _write_png_rgb(b_path, s["image_b"])
        _write_png_mask(m_path, s["mask"])
        rows.append({
            "a": str(a_path), "b": str(b_path), "mask": str(m_path),
            "source": "synthetic_dev",
        })

    manifest = out / f"{split}.jsonl"
    with open(manifest, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    ok(f"wrote {len(rows)} synthetic change pairs -> {manifest}")
    return manifest


def write_synthetic_fusion_dataset(root: str | Path, *, n: int = 64, size: int = 64,
                                   num_classes: int = 6, seed: int = 42) -> Path:
    """Materialise a synthetic optical/SAR fusion dataset + manifest."""
    root = Path(root)
    out = root / "synthetic_fusion"
    (out / "optical").mkdir(parents=True, exist_ok=True)
    (out / "sar").mkdir(parents=True, exist_ok=True)
    (out / "label").mkdir(parents=True, exist_ok=True)

    samples = make_synthetic_fusion_dataset(n=n, size=size, num_classes=num_classes, seed=seed)
    rows: list[dict[str, Any]] = []
    for i, s in enumerate(samples):
        o_path = out / "optical" / f"{i:05d}.png"
        s_path = out / "sar" / f"{i:05d}.png"
        l_path = out / "label" / f"{i:05d}.tif"
        _write_png_rgb(o_path, s["optical"])
        _write_png_rgb(s_path, s["sar"])
        _write_label_tif(l_path, s["label"])
        rows.append({
            "optical": str(o_path), "sar": str(s_path), "label": str(l_path),
            "source": "synthetic_fusion",
        })

    manifest = out / "manifest.jsonl"
    with open(manifest, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")
    ok(f"wrote {len(rows)} synthetic fusion triples -> {manifest}")
    return manifest


def write_levir_cd_manifests(root: str | Path) -> dict[str, Path]:
    """Create manifests for the official LEVIR-CD train/val/test folder layout."""
    root = Path(root).resolve()
    manifests: dict[str, Path] = {}
    extensions = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}
    for split in ("train", "val", "test"):
        split_root = root / split
        if not split_root.is_dir():
            raise FileNotFoundError(f"LEVIR-CD split directory not found: {split_root}")
        folders = {name: split_root / name for name in ("A", "B", "label")}
        missing = [str(path) for path in folders.values() if not path.is_dir()]
        if missing:
            raise FileNotFoundError(
                f"LEVIR-CD split '{split}' is missing expected folders: {', '.join(missing)}"
            )
        files = {
            key: {path.stem: path for path in folder.iterdir()
                  if path.is_file() and path.suffix.lower() in extensions}
            for key, folder in folders.items()
        }
        name_sets = {key: set(value) for key, value in files.items()}
        if (
            not name_sets["A"]
            or name_sets["A"] != name_sets["B"]
            or name_sets["A"] != name_sets["label"]
        ):
            counts = {key: len(value) for key, value in files.items()}
            raise ValueError(
                f"LEVIR-CD '{split}' image/mask names do not match or are empty: {counts}"
            )
        rows = [
            {
                "a": str(files["A"][name].resolve()),
                "b": str(files["B"][name].resolve()),
                "mask": str(files["label"][name].resolve()),
            }
            for name in sorted(name_sets["A"])
        ]
        manifest = root / f"{split}.jsonl"
        manifest.write_text(
            "".join(json.dumps(row) + "\n" for row in rows),
            encoding="utf-8",
        )
        manifests[split] = manifest
        ok(f"wrote {len(rows)} LEVIR-CD {split} pairs -> {manifest}")
    return manifests


# --------------------------------------------------------------------------- #
# Official dataset layout + guidance
# --------------------------------------------------------------------------- #

_OFFICIAL = {
    "levir_cd": {
        "task": "BI_TEMPORAL_CHANGE",
        "schema": "{a, b, mask}",
        "url": "https://chenhao.in/LEVIR/",
        "license": "Research use; cite Chen & Shi (2020).",
    },
    "cdvqa": {
        "task": "BI_TEMPORAL_CHANGE / VQA",
        "schema": "{a, b, mask} or {image, question, answer}",
        "url": "https://github.com/ChangeDetectionVQA (see paper)",
        "license": "Research use.",
    },
    "bigearthnet_txt": {
        "task": "IMAGE_CAPTIONING",
        "schema": "{image, references: [caption, ...]}",
        "url": "https://bigearth.net/",
        "license": "BigEarthNet: CC BY 4.0 (see dataset site).",
    },
    "vrsbench": {
        "task": "SINGLE_IMAGE_VQA / CAPTIONING / GROUNDING",
        "schema": "{image, question, answer, references?}",
        "url": "https://huggingface.co/datasets/xiang709/VRSBench",
        "license": "Research use (see dataset card).",
    },
    "rsvqa": {
        "task": "SINGLE_IMAGE_VQA",
        "schema": "{image, question, answer, references?}",
        "url": "https://rsvqa.sylvainlobry.com/",
        "license": "Research use (see dataset site).",
    },
}


def _write_official_layout(root: Path) -> None:
    section("official dataset layout")
    for name, meta in _OFFICIAL.items():
        d = root / name
        d.mkdir(parents=True, exist_ok=True)
        readme = d / "README.md"
        readme.write_text(
            f"# {name}\n\n"
            f"Task: `{meta['task']}`\n\n"
            f"Expected manifest (JSONL, one object per line): `{meta['schema']}`\n\n"
            f"Source: {meta['url']}\n\n"
            f"License: {meta['license']}\n\n"
            "Generate the manifest with paths relative to this directory. The\n"
            "evaluator reads `<dataset>/val.jsonl`; missing manifests are reported\n"
            "as UNAVAILABLE (never simulated).\n",
            encoding="utf-8",
        )
        kv(name, f"layout ready ({meta['task']})")
    info("Populate each directory with the official split, then generate val.jsonl.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=settings.DATASET_DIR,
                        help="dataset root (default: settings.DATASET_DIR)")
    parser.add_argument("--n", type=int, default=64, help="synthetic sample count")
    parser.add_argument("--size", type=int, default=64, help="synthetic patch size")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--num-classes", type=int, default=6,
                        help="fusion class count")
    parser.add_argument("--levir-cd", action="store_true",
                        help="generate train/val/test manifests from an extracted LEVIR-CD folder")
    parser.add_argument("--no-synthetic", action="store_true",
                        help="only create the official dataset layout")
    args = parser.parse_args(argv)

    settings.ensure_directories()
    root = Path(args.root)
    root.mkdir(parents=True, exist_ok=True)

    banner("SatQuery AI — dataset preparation")
    kv("dataset root", root)

    if args.levir_cd:
        manifests = write_levir_cd_manifests(root / "levir_cd")
        for split, manifest in manifests.items():
            kv(f"LEVIR-CD {split}", manifest)
        return 0

    if not args.no_synthetic:
        section("synthetic development data")
        write_synthetic_change_dataset(root, n=args.n, size=args.size, seed=args.seed)
        write_synthetic_fusion_dataset(root, n=args.n, size=args.size,
                                       num_classes=args.num_classes, seed=args.seed)

    _write_official_layout(root)
    print()
    ok("dataset preparation complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
