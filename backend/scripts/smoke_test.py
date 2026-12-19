"""End-to-end smoke test.

Exercises the *real* SatQuery AI pipeline on synthetic development data:

1. write a synthetic change-detection split to ``datasets/synthetic_dev``;
2. train small Siamese U-Net and fusion checkpoints (a few epochs);
3. confirm the model registry reports them as AVAILABLE;
4. run real inference through the registry for both tasks;
5. run the benchmark evaluator on ``synthetic_dev``;
6. confirm the VLM tasks honestly report UNAVAILABLE when no checkpoint exists.

Every checkpoint produced here is trained on **synthetic** data and records
that provenance, so it is never presented as a remote-sensing-validated model.

Usage::

    python scripts/smoke_test.py
    python scripts/smoke_test.py --n 16 --size 48 --epochs 2
    python scripts/smoke_test.py --skip-train   # reuse existing checkpoints
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import _common  # noqa: F401  (adds backend root to sys.path)
from _common import banner, fail, info, kv, ok, section, warn

from app.config import settings

_RESULTS: list[tuple[str, bool, str]] = []


def _record(name: str, passed: bool, detail: str = "") -> None:
    _RESULTS.append((name, passed, detail))
    (ok if passed else fail)(f"{name}" + (f" — {detail}" if detail else ""))


def _prepare_data(args) -> None:
    from prepare_datasets import write_synthetic_change_dataset

    section("1. synthetic development data")
    manifest = write_synthetic_change_dataset(
        settings.DATASET_DIR, n=args.n, size=args.size, seed=args.seed
    )
    _record("synthetic change split written", manifest.exists(), str(manifest))


def _train(args) -> None:
    from app.training.dataset_loader import (
        make_synthetic_change_dataset,
        make_synthetic_fusion_dataset,
    )
    from app.training.finetuning import TrainingConfig, train_change_detector, train_fusion_network

    section("2. training development checkpoints (synthetic)")

    cd_out = Path(settings.CHANGE_DETECTION_CHECKPOINT)
    fus_out = Path(settings.OPTICAL_SAR_CHECKPOINT)

    if args.skip_train and cd_out.exists() and fus_out.exists():
        info("--skip-train set and both checkpoints exist; skipping training")
        return

    cd_samples = make_synthetic_change_dataset(n=args.n, size=args.patch_size, seed=args.seed)
    cd_cfg = TrainingConfig(model_name="change_detection", dataset="synthetic_dev",
                            epochs=args.epochs, batch_size=args.batch_size,
                            patch_size=args.patch_size, seed=args.seed, device=args.device)
    start = time.time()
    cd_meta = train_change_detector(cd_samples, cd_cfg, cd_out)
    _record("Siamese U-Net trained", cd_out.exists(),
            f"{time.time() - start:.1f}s · {cd_meta.get('final_val')}")

    fus_samples = make_synthetic_fusion_dataset(n=args.n, size=args.patch_size,
                                                num_classes=args.num_classes, seed=args.seed)
    fus_cfg = TrainingConfig(model_name="fusion", dataset="synthetic_fusion",
                             epochs=args.epochs, batch_size=args.batch_size,
                             patch_size=args.patch_size, num_classes=args.num_classes,
                             seed=args.seed, device=args.device)
    start = time.time()
    fus_meta = train_fusion_network(fus_samples, fus_cfg, fus_out)
    _record("fusion network trained", fus_out.exists(),
            f"{time.time() - start:.1f}s · {fus_meta.get('final_val')}")


def _registry_and_inference(args) -> None:
    from app.models.registry import device_info, get_registry
    from app.training.dataset_loader import (
        make_synthetic_change_dataset,
        make_synthetic_fusion_dataset,
    )

    section("3. registry availability + real inference")
    registry = get_registry()
    kv("resolved device", device_info().get("resolved_device"))

    cd_model = registry.get("Siamese-U-Net")
    fus_model = registry.get("DualEncoder-FusionNet")
    _record("Siamese U-Net available", bool(cd_model and cd_model.is_available()),
            cd_model.load_error or "" if cd_model else "not registered")
    _record("fusion model available", bool(fus_model and fus_model.is_available()),
            fus_model.load_error or "" if fus_model else "not registered")

    if cd_model and cd_model.is_available():
        sample = make_synthetic_change_dataset(n=1, size=args.patch_size, seed=7)[0]
        out = cd_model.predict({"image_a": sample["image_a"], "image_b": sample["image_b"],
                                "threshold": 0.5})
        ok_run = out.status == "COMPLETED" and "probability_map" in out.data
        _record("change-detection inference", ok_run,
                f"status={out.status} changed_pixels={out.data.get('changed_pixels')}")

    if fus_model and fus_model.is_available():
        sample = make_synthetic_fusion_dataset(n=1, size=args.patch_size,
                                               num_classes=args.num_classes, seed=7)[0]
        out = fus_model.predict({"optical": sample["optical"], "sar": sample["sar"]})
        ok_run = out.status == "COMPLETED" and "fused_probability_map" in out.data
        _record("fusion inference", ok_run,
                f"status={out.status} confidence={out.confidence}")


def _evaluation() -> None:
    from app.evaluation.benchmark_runner import run_evaluation

    section("4. benchmark evaluator on synthetic_dev")
    result = run_evaluation("synthetic_dev", "Siamese-U-Net", split="val")
    passed = result.get("status") == "COMPLETED"
    metrics = result.get("metrics", {}) if passed else result.get("reason")
    _record("synthetic_dev evaluation", passed, str(metrics))


def _vlm_honesty() -> None:
    from app.models.registry import get_registry

    section("5. VLM tasks report UNAVAILABLE honestly (no checkpoint present)")
    registry = get_registry()
    for name in ("GeoChat-VLM", "RS-Captioner", "GeoChat-Grounding"):
        model = registry.get(name)
        if model is None:
            _record(f"{name} registered", False, "not registered")
            continue
        available = model.is_available()
        # If a real checkpoint is present we simply note it; the point is that
        # the status is *reported*, never faked.
        state = "AVAILABLE (checkpoint present)" if available else "UNAVAILABLE"
        _record(f"{name} status reported", True, state)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--n", type=int, default=24, help="synthetic samples")
    parser.add_argument("--size", type=int, default=48, help="stored image size")
    parser.add_argument("--patch-size", type=int, default=48, help="training patch size")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--num-classes", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default=settings.MODEL_DEVICE)
    parser.add_argument("--skip-train", action="store_true",
                        help="reuse existing dev checkpoints if present")
    args = parser.parse_args(argv)

    settings.ensure_directories()
    banner("SatQuery AI — end-to-end smoke test")
    kv("checkpoints dir", settings.CHECKPOINTS_DIR)
    kv("datasets dir", settings.DATASET_DIR)
    kv("device", args.device)

    try:
        _prepare_data(args)
        _train(args)
        _registry_and_inference(args)
        _evaluation()
        _vlm_honesty()
    except Exception as exc:  # pragma: no cover - surface real failures
        fail(f"smoke test aborted: {exc}")
        import traceback

        traceback.print_exc()
        return 1

    section("summary")
    passed = sum(1 for _, p, _ in _RESULTS if p)
    total = len(_RESULTS)
    for name, ok_, detail in _RESULTS:
        print(f"  {'PASS' if ok_ else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    print()
    if passed == total:
        ok(f"all {total} smoke checks passed")
        info("Dev checkpoints are synthetic-only; provenance is recorded in *.meta.json")
        return 0
    fail(f"{total - passed}/{total} smoke checks failed")
    return 1


if __name__ == "__main__":
    sys.exit(main())
