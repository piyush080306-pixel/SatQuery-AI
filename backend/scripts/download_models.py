"""Download the remote-sensing vision-language checkpoints.

This script only ever fetches *real* pretrained/adapted weights from the
Hugging Face Hub. It never fabricates a checkpoint and it never claims a model
is present when the download failed.

Typical use::

    # Show what the registry knows about, and whether each model is available
    python scripts/download_models.py --list

    # Actually download the default VQA model into the local cache
    python scripts/download_models.py --task vqa --yes

The 7B GeoChat checkpoint is large (tens of GB) and realistically needs a GPU
to run; without ``--yes`` this script only reports what would be downloaded.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import _common  # noqa: F401  (adds backend root to sys.path)
from _common import banner, fail, info, kv, ok, section, warn

from app.config import settings


TASK_TO_MODEL_ID = {
    "vqa": settings.VQA_MODEL_ID,
    "caption": settings.CAPTION_MODEL_ID,
    "grounding": settings.GROUNDING_MODEL_ID,
}


def _list_models() -> int:
    from app.models.registry import device_info, get_registry

    registry = get_registry()
    banner("Registered models and availability")
    dev = device_info()
    kv("resolved device", dev.get("resolved_device"))
    kv("cuda available", dev.get("cuda_available"))
    print()
    for model in registry.list_models():
        available = model.is_available()
        status = "AVAILABLE" if available else "UNAVAILABLE"
        print(f"  {model.name:<26} {status:<12} {model.metadata.model_type}")
        ckpt = model.metadata.checkpoint_path
        if ckpt:
            print(f"      checkpoint: {ckpt}")
        if not available and model.load_error:
            print(f"      reason:     {model.load_error}")
    print()
    info("Run this script with --yes to download the VLM checkpoints.")
    return 0


def _download(model_id: str, cache_dir: str, token: str | None, yes: bool) -> int:
    from app.models.vlm_backend import model_cached_locally

    banner(f"Model download: {model_id}")
    kv("cache dir", cache_dir)
    kv("already cached", model_cached_locally(model_id, cache_dir))

    if model_cached_locally(model_id, cache_dir):
        ok("checkpoint already present in the local cache; nothing to do")
        return 0

    if not yes:
        warn("checkpoint is NOT present locally")
        info("re-run with --yes to download it (this can be many GB)")
        info(f"target: {Path(cache_dir)}")
        return 0

    try:
        from huggingface_hub import snapshot_download
    except Exception as exc:  # pragma: no cover
        fail(f"huggingface_hub is not installed ({exc})")
        return 2

    section("downloading")
    try:
        path = snapshot_download(
            repo_id=model_id,
            cache_dir=cache_dir,
            token=token or None,
            resume_download=True,
        )
    except Exception as exc:
        fail(f"download failed: {exc}")
        info("No checkpoint was written; the model will keep reporting UNAVAILABLE.")
        return 1

    ok(f"downloaded to {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--task", choices=sorted(TASK_TO_MODEL_ID), default="vqa",
                        help="which VLM task checkpoint to download (default: vqa)")
    parser.add_argument("--model-id", default=None,
                        help="explicit Hugging Face repo id (overrides --task)")
    parser.add_argument("--cache-dir", default=settings.MODEL_CACHE_DIR,
                        help="local Hugging Face cache directory")
    parser.add_argument("--token", default=settings.HF_TOKEN or None,
                        help="Hugging Face access token for gated repos")
    parser.add_argument("--list", action="store_true",
                        help="list registered models and their availability, then exit")
    parser.add_argument("--yes", action="store_true",
                        help="actually download (without this the script only reports)")
    args = parser.parse_args(argv)

    settings.ensure_directories()

    if args.list:
        return _list_models()

    model_id = args.model_id or TASK_TO_MODEL_ID[args.task]
    return _download(model_id, args.cache_dir, args.token, args.yes)


if __name__ == "__main__":
    sys.exit(main())
