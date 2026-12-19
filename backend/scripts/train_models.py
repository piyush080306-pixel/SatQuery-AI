"""Train the locally-owned SatQuery AI models.

Only models that are trained **from real code on real (or explicitly
synthetic) data** are produced here:

* ``change_detection`` — Siamese U-Net trained on ``{a, b, mask}`` pairs.
* ``fusion``           — dual-encoder optical/SAR network trained on
  ``{optical, sar, label}`` triples.
* ``vlm``              — LoRA fine-tuning of a remote-sensing VLM on
  ``{image, question, answer}`` records (requires ``transformers`` + ``peft``
  and a downloadable/available base model; reports UNAVAILABLE otherwise).

When ``--dataset synthetic_dev`` (the default) is used, the checkpoint
provenance explicitly records that it was trained on synthetic data and is
**not** a remote-sensing-validated model.

Examples::

    python scripts/train_models.py --model change_detection --epochs 5
    python scripts/train_models.py --model fusion --epochs 5
    python scripts/train_models.py --model change_detection --manifest datasets/levir_cd/train.jsonl
    python scripts/train_models.py --model vlm --manifest datasets/vrsbench/train.jsonl \\
        --base-model MBZUAI/GeoChat-7B
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import _common  # noqa: F401  (adds backend root to sys.path)
from _common import banner, fail, info, kv, ok, section

from app.config import settings
from app.training.finetuning import TrainingConfig


def _load_samples(model: str, args) -> tuple[list[dict], str]:
    """Return ``(samples, dataset_label)`` for the requested model."""
    from app.training.dataset_loader import (
        ChangeDetectionDataset,
        FusionDataset,
        make_synthetic_change_dataset,
        make_synthetic_fusion_dataset,
    )

    if args.manifest:
        path = Path(args.manifest)
        if not path.exists():
            raise FileNotFoundError(f"manifest not found: {path}")
        if model == "change_detection":
            ds = ChangeDetectionDataset(path, size=args.patch_size)
            return [ds[i] for i in range(len(ds))], f"manifest:{path.parent.name}:{path.stem}"
        if model == "fusion":
            ds = FusionDataset(path, size=args.patch_size)
            return [ds[i] for i in range(len(ds))], f"manifest:{path.parent.name}:{path.stem}"
        raise ValueError(f"--manifest is not used for model '{model}'")

    if model == "change_detection":
        return (
            make_synthetic_change_dataset(n=args.n, size=args.patch_size, seed=args.seed),
            "synthetic_dev",
        )
    if model == "fusion":
        return (
            make_synthetic_fusion_dataset(
                n=args.n, size=args.patch_size, num_classes=args.num_classes, seed=args.seed
            ),
            "synthetic_fusion",
        )
    raise ValueError(f"unknown model '{model}'")


def _base_config(args) -> TrainingConfig:
    if args.config:
        config = TrainingConfig.from_file(args.config)
    else:
        config = TrainingConfig()
    config.epochs = args.epochs
    config.batch_size = args.batch_size
    config.learning_rate = args.learning_rate
    config.patch_size = args.patch_size
    config.num_classes = args.num_classes
    config.seed = args.seed
    config.device = args.device
    return config


def _train_change_or_fusion(model: str, args) -> int:
    from app.training.finetuning import train_change_detector, train_fusion_network

    samples, dataset_label = _load_samples(model, args)
    config = _base_config(args)
    config.model_name = model
    config.dataset = dataset_label

    if args.out:
        out_path = Path(args.out)
    elif model == "change_detection":
        out_path = Path(settings.CHANGE_DETECTION_CHECKPOINT)
    else:
        out_path = Path(settings.OPTICAL_SAR_CHECKPOINT)

    section(f"training {model}")
    kv("dataset", dataset_label)
    kv("samples", len(samples))
    kv("epochs", config.epochs)
    kv("batch size", config.batch_size)
    kv("patch size", config.patch_size)
    kv("device", config.device)
    kv("output", out_path)

    def on_epoch(record: dict) -> None:
        info("epoch " + ", ".join(f"{k}={v}" for k, v in record.items()))

    if model == "change_detection":
        meta = train_change_detector(samples, config, out_path, on_epoch=on_epoch)
    else:
        meta = train_fusion_network(samples, config, out_path, on_epoch=on_epoch)

    print()
    ok(f"checkpoint saved: {meta.get('checkpoint_path', out_path)}")
    kv("sha256", str(meta.get("sha256", ""))[:16])
    kv("final val", meta.get("final_val", {}))
    if dataset_label.startswith("synthetic"):
        info("PROVENANCE: trained on SYNTHETIC data — not a remote-sensing model.")
    return 0


def _train_vlm(args) -> int:
    from app.training.dataset_loader import VQADataset
    from app.training.finetuning import finetune_vlm_lora

    if not args.manifest:
        fail("--manifest is required for VLM fine-tuning (image/question/answer JSONL)")
        return 2

    base_model = args.base_model or settings.VQA_MODEL_ID
    config = _base_config(args)
    config.model_name = "vlm_lora"
    config.dataset = f"manifest:{Path(args.manifest).name}"

    section("LoRA fine-tuning")
    kv("base model", base_model)
    kv("manifest", args.manifest)
    kv("output dir", args.out or (settings.CHECKPOINTS_DIR + "/vlm_lora"))

    try:
        ds = VQADataset(args.manifest)
        records = [ds[i] for i in range(len(ds))]
        meta = finetune_vlm_lora(
            base_model,
            records,
            config,
            args.out or (settings.CHECKPOINTS_DIR + "/vlm_lora"),
            on_step=lambda s: info("step " + str(s)),
        )
    except Exception as exc:
        fail(f"VLM fine-tuning unavailable: {exc}")
        info("No adapter was written; the VLM keeps reporting UNAVAILABLE.")
        return 1

    ok(f"LoRA adapter written to {meta.get('adapter_dir')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", required=True,
                        choices=["change_detection", "fusion", "vlm"])
    parser.add_argument("--manifest", default=None,
                        help="JSONL manifest (real dataset). Omit for synthetic data.")
    parser.add_argument("--dataset", default=None,
                        help="dataset label override (informational)")
    parser.add_argument("--out", default=None, help="output checkpoint/dir path")
    parser.add_argument("--config", default=None, help="JSON TrainingConfig file")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--patch-size", type=int, default=64)
    parser.add_argument("--num-classes", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n", type=int, default=64,
                        help="synthetic sample count when no manifest is given")
    parser.add_argument("--device", default=settings.MODEL_DEVICE)
    parser.add_argument("--base-model", default=None,
                        help="base HF model id for VLM fine-tuning")
    args = parser.parse_args(argv)

    settings.ensure_directories()
    banner(f"SatQuery AI — train model: {args.model}")

    try:
        if args.model == "vlm":
            return _train_vlm(args)
        return _train_change_or_fusion(args.model, args)
    except FileNotFoundError as exc:
        fail(str(exc))
        return 2
    except Exception as exc:  # pragma: no cover - surface real errors
        fail(f"training failed: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
