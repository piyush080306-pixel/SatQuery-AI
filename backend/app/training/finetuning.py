"""Training / fine-tuning loops.

Implements genuine PyTorch training for:

* the Siamese U-Net change detector, and
* the optical-SAR fusion network,

plus LoRA fine-tuning for the VLM (via PEFT) when a base VLM is available.

Every loop reports real, computed metrics and saves a checkpoint with
provenance. Nothing here fabricates metrics: a loop that cannot run raises.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

from app.core.exceptions import ModelUnavailableError
from app.core.logging import get_logger
from app.training.checkpoint_manager import save_checkpoint
from app.training.preprocessing import TrainAugmentConfig, augment_pair, set_seed

logger = get_logger(__name__)


@dataclass
class TrainingConfig:
    model_name: str = "siamese_unet"
    dataset: str = "synthetic_dev"
    training_method: str = "supervised"
    epochs: int = 5
    batch_size: int = 4
    learning_rate: float = 1e-3
    weight_decay: float = 1e-4
    mixed_precision: bool = False
    gradient_accumulation_steps: int = 1
    save_checkpoints: bool = True
    seed: int = 42
    patch_size: int = 64
    num_classes: int = 6
    device: str = "auto"
    val_fraction: float = 0.2
    lora: dict[str, Any] = field(default_factory=dict)
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_file(cls, path: str | Path) -> "TrainingConfig":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_name": self.model_name, "dataset": self.dataset,
            "training_method": self.training_method, "epochs": self.epochs,
            "batch_size": self.batch_size, "learning_rate": self.learning_rate,
            "weight_decay": self.weight_decay, "mixed_precision": self.mixed_precision,
            "gradient_accumulation_steps": self.gradient_accumulation_steps,
            "seed": self.seed, "patch_size": self.patch_size, "num_classes": self.num_classes,
            "val_fraction": self.val_fraction, "lora": self.lora, "extra": self.extra,
        }


def _require_torch():
    try:
        import torch

        return torch
    except Exception as exc:  # pragma: no cover
        raise ModelUnavailableError(f"PyTorch is required for training ({exc})") from exc


def _resolve_device(pref: str) -> str:
    from app.models.registry import resolve_device

    return resolve_device(pref)


def _batch_change(samples: list[dict[str, Any]], indices: list[int], size: int,
                  augment: bool, rng: np.random.Generator) -> tuple[Any, Any, Any]:
    torch = _require_torch()
    from app.geospatial.resampling import RasterData, resample_to_shape

    a_list, b_list, m_list = [], [], []
    cfg = TrainAugmentConfig()
    for i in indices:
        s = samples[i]
        a = np.asarray(s["image_a"], dtype=np.float32)
        b = np.asarray(s["image_b"], dtype=np.float32)
        m = np.asarray(s["mask"], dtype=np.float32)
        a = resample_to_shape(RasterData(a), size, size).raster.array
        b = resample_to_shape(RasterData(b), size, size).raster.array
        m = (resample_to_shape(RasterData(m[None]), size, size, "nearest").raster.array[0] > 0.5).astype(np.float32)
        if augment:
            a, b, m = augment_pair(a, b, m, cfg, rng)
        a_list.append(a); b_list.append(b); m_list.append(m)
    return (
        torch.from_numpy(np.stack(a_list)),
        torch.from_numpy(np.stack(b_list)),
        torch.from_numpy(np.stack(m_list)).unsqueeze(1),
    )


def train_change_detector(samples: list[dict[str, Any]], config: TrainingConfig,
                          out_path: str | Path,
                          on_epoch: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """Train the Siamese U-Net on ``samples`` and save a checkpoint."""
    torch = _require_torch()
    from app.models.change_detection.siamese_unet import SiameseUNet

    set_seed(config.seed)
    device = _resolve_device(config.device)
    rng = np.random.default_rng(config.seed)

    n = len(samples)
    if n < 2:
        raise ValueError("At least two labeled samples are required for training.")
    val_n = max(1, int(n * config.val_fraction))
    permutation = rng.permutation(n).tolist()
    val_idx = permutation[:val_n]
    train_idx = permutation[val_n:]

    model = SiameseUNet(in_channels=int(samples[0]["image_a"].shape[0]),
                        base_channels=16, depth=3).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=config.learning_rate,
                                  weight_decay=config.weight_decay)
    positive_pixels = sum(float(np.asarray(samples[i]["mask"]).sum()) for i in train_idx)
    total_pixels = sum(int(np.asarray(samples[i]["mask"]).size) for i in train_idx)
    negative_pixels = max(total_pixels - positive_pixels, 0.0)
    positive_weight = min(max(negative_pixels / max(positive_pixels, 1.0), 1.0), 50.0)
    loss_fn = torch.nn.BCEWithLogitsLoss(
        pos_weight=torch.tensor([positive_weight], dtype=torch.float32, device=device)
    )
    scaler = torch.cuda.amp.GradScaler(enabled=config.mixed_precision and device == "cuda")

    history: list[dict[str, Any]] = []
    start = time.time()
    for epoch in range(config.epochs):
        model.train()
        perm = rng.permutation(train_idx)
        epoch_loss = 0.0
        batches = 0
        optimizer.zero_grad(set_to_none=True)
        for step, start_i in enumerate(range(0, len(perm), config.batch_size)):
            idx = [int(x) for x in perm[start_i:start_i + config.batch_size]]
            a, b, m = _batch_change(samples, idx, config.patch_size, True, rng)
            a, b, m = a.to(device), b.to(device), m.to(device)
            with torch.autocast(device_type="cuda", enabled=config.mixed_precision and device == "cuda"):
                logits = model(a, b)
                bce_loss = loss_fn(logits, m)
                probabilities = torch.sigmoid(logits)
                intersection = (probabilities * m).sum(dim=(1, 2, 3))
                dice_denominator = probabilities.sum(dim=(1, 2, 3)) + m.sum(dim=(1, 2, 3))
                dice_loss = 1.0 - ((2.0 * intersection + 1.0) / (dice_denominator + 1.0))
                loss = (0.5 * bce_loss + 0.5 * dice_loss.mean()) / config.gradient_accumulation_steps
            scaler.scale(loss).backward()
            if (step + 1) % config.gradient_accumulation_steps == 0:
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
            epoch_loss += float(loss.item()) * config.gradient_accumulation_steps
            batches += 1

        val_metrics = evaluate_change_detector(model, samples, val_idx, config, device)
        record = {"epoch": epoch + 1, "train_loss": round(epoch_loss / max(batches, 1), 6),
                  **val_metrics}
        history.append(record)
        logger.info("train_epoch", **record)
        if on_epoch:
            on_epoch(record)

    meta = {
        "architecture": {"in_channels": int(samples[0]["image_a"].shape[0]),
                          "base_channels": 16, "depth": 3},
        "training": config.to_dict(),
        "dataset": config.dataset,
        "positive_class_weight": round(positive_weight, 4),
        "history": history,
        "final_val": history[-1] if history else {},
        "training_seconds": round(time.time() - start, 2),
        "device": device,
        "provenance_note": (
            "Trained by SatQuery AI. Synthetic dataset labels indicate pipeline-only "
            "training and are not remote-sensing-validated. Real dataset labels record "
            "the manifest used; evaluate on a held-out split before production use."
        ),
    }
    if config.save_checkpoints:
        meta = save_checkpoint(out_path, model.state_dict(), meta)
    return meta


def evaluate_change_detector(model, samples: list[dict[str, Any]], indices: list[int],
                             config: TrainingConfig, device: str) -> dict[str, Any]:
    torch = _require_torch()
    rng = np.random.default_rng(config.seed + 1)
    model.eval()
    tp = fp = fn = tn = 0
    with torch.inference_mode():
        for start_i in range(0, len(indices), config.batch_size):
            idx = indices[start_i:start_i + config.batch_size]
            a, b, m = _batch_change(samples, idx, config.patch_size, False, rng)
            logits = model(a.to(device), b.to(device))
            pred = (torch.sigmoid(logits) >= 0.5).cpu().numpy().astype(np.uint8)
            truth = m.numpy().astype(np.uint8)
            tp += int(((pred == 1) & (truth == 1)).sum())
            fp += int(((pred == 1) & (truth == 0)).sum())
            fn += int(((pred == 0) & (truth == 1)).sum())
            tn += int(((pred == 0) & (truth == 0)).sum())
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    iou = tp / (tp + fp + fn) if (tp + fp + fn) else 0.0
    acc = (tp + tn) / max(tp + tn + fp + fn, 1)
    return {"precision": round(precision, 6), "recall": round(recall, 6),
            "f1": round(f1, 6), "iou": round(iou, 6), "accuracy": round(acc, 6)}


def train_fusion_network(samples: list[dict[str, Any]], config: TrainingConfig,
                         out_path: str | Path,
                         on_epoch: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """Train the dual-encoder optical-SAR fusion network."""
    torch = _require_torch()
    from app.models.optical_sar.fusion_network import OpticalSARFusionNet

    set_seed(config.seed)
    device = _resolve_device(config.device)
    rng = np.random.default_rng(config.seed)

    n = len(samples)
    val_n = max(1, int(n * config.val_fraction))
    train_idx = list(range(n - val_n)) or [0]
    val_idx = list(range(n - val_n, n)) or train_idx

    oc = int(samples[0]["optical"].shape[0])
    sc = int(samples[0]["sar"].shape[0])
    model = OpticalSARFusionNet(optical_channels=oc, sar_channels=sc,
                                embed_dim=64, num_classes=config.num_classes).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=config.learning_rate,
                                  weight_decay=config.weight_decay)
    loss_fn = torch.nn.CrossEntropyLoss()

    def _batch(indices, size, augment):
        o_list, s_list, l_list = [], [], []
        for i in indices:
            s = samples[i]
            o = np.asarray(s["optical"], dtype=np.float32)
            sar = np.asarray(s["sar"], dtype=np.float32)
            lab = np.asarray(s["label"], dtype=np.int64)
            if o.shape[-1] != size:
                from app.geospatial.resampling import RasterData, resample_to_shape
                o = resample_to_shape(RasterData(o), size, size).raster.array
                sar = resample_to_shape(RasterData(sar), size, size).raster.array
                lab = resample_to_shape(RasterData(lab[None].astype(np.float32)), size, size, "nearest").raster.array[0].astype(np.int64)
            o_list.append(o); s_list.append(sar); l_list.append(lab)
        return (torch.from_numpy(np.stack(o_list)), torch.from_numpy(np.stack(s_list)),
                torch.from_numpy(np.stack(l_list)))

    history: list[dict[str, Any]] = []
    start = time.time()
    for epoch in range(config.epochs):
        model.train()
        perm = rng.permutation(train_idx)
        epoch_loss = 0.0
        batches = 0
        for start_i in range(0, len(perm), config.batch_size):
            idx = [int(x) for x in perm[start_i:start_i + config.batch_size]]
            o, s, lab = _batch(idx, config.patch_size, True)
            logits = model(o.to(device), s.to(device))["fused"]
            loss = loss_fn(logits, lab.to(device))
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            epoch_loss += float(loss.item())
            batches += 1

        model.eval()
        correct = total = 0
        with torch.inference_mode():
            for start_i in range(0, len(val_idx), config.batch_size):
                idx = val_idx[start_i:start_i + config.batch_size]
                o, s, lab = _batch(idx, config.patch_size, False)
                pred = model(o.to(device), s.to(device))["fused"].argmax(1).cpu()
                correct += int((pred == lab).sum())
                total += int(lab.numel())
        acc = correct / max(total, 1)
        record = {"epoch": epoch + 1, "train_loss": round(epoch_loss / max(batches, 1), 6),
                  "val_accuracy": round(acc, 6)}
        history.append(record)
        logger.info("fusion_train_epoch", **record)
        if on_epoch:
            on_epoch(record)

    meta = {
        "architecture": {"optical_channels": oc, "sar_channels": sc,
                          "embed_dim": 64, "num_classes": config.num_classes},
        "training": config.to_dict(),
        "dataset": config.dataset,
        "history": history,
        "final_val": history[-1] if history else {},
        "training_seconds": round(time.time() - start, 2),
        "device": device,
        "provenance_note": (
            "Trained by SatQuery AI. If dataset == 'synthetic_dev', this checkpoint was "
            "trained on synthetic data and is NOT a remote-sensing-validated fusion model."
        ),
    }
    if config.save_checkpoints:
        meta = save_checkpoint(out_path, model.state_dict(), meta)
    return meta


def finetune_vlm_lora(base_model_id: str, records: list[dict[str, Any]],
                      config: TrainingConfig, out_dir: str | Path,
                      on_step: Callable[[dict[str, Any]], None] | None = None) -> dict[str, Any]:
    """LoRA fine-tune a VLM on image-text records.

    Requires ``torch``, ``transformers`` and ``peft`` plus an available base
    model. Raises :class:`ModelUnavailableError` otherwise — it never pretends
    to have trained.
    """
    torch = _require_torch()
    try:
        from transformers import AutoProcessor, AutoTokenizer
        from transformers import AutoModelForVision2Seq
        from peft import get_peft_model
    except Exception as exc:  # pragma: no cover
        raise ModelUnavailableError(f"transformers/peft required for VLM fine-tuning ({exc})") from exc

    from app.config import settings
    from app.training.lora_config import LoRASettings, build_lora_config

    set_seed(config.seed)
    device = _resolve_device(config.device)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    processor = AutoProcessor.from_pretrained(base_model_id, trust_remote_code=True,
                                              cache_dir=settings.MODEL_CACHE_DIR)
    model = AutoModelForVision2Seq.from_pretrained(base_model_id, trust_remote_code=True,
                                                   cache_dir=settings.MODEL_CACHE_DIR,
                                                   torch_dtype=torch.float32)
    lora_settings = LoRASettings(**(config.lora or {}))
    model = get_peft_model(model, build_lora_config(lora_settings))
    model.to(device)

    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=config.learning_rate, weight_decay=config.weight_decay,
    )

    from PIL import Image

    history: list[dict[str, Any]] = []
    for epoch in range(config.epochs):
        model.train()
        total_loss = 0.0
        steps = 0
        for i, rec in enumerate(records):
            image = Image.open(rec["image"]).convert("RGB")
            messages = [{"role": "user", "content": [
                {"type": "image"}, {"type": "text", "text": rec["question"]}]},
                {"role": "assistant", "content": [{"type": "text", "text": rec["answer"]}]}]
            prompt = processor.apply_chat_template(messages, add_generation_prompt=False)
            inputs = processor(text=prompt, images=[image], return_tensors="pt")
            inputs = {k: v.to(device) if hasattr(v, "to") else v for k, v in inputs.items()}
            labels = inputs["input_ids"].clone()
            outputs = model(**inputs, labels=labels)
            loss = outputs.loss
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())
            steps += 1
            if on_step:
                on_step({"epoch": epoch + 1, "step": i + 1, "loss": float(loss.item())})
        record = {"epoch": epoch + 1, "train_loss": round(total_loss / max(steps, 1), 6)}
        history.append(record)
        logger.info("vlm_epoch", **record)

    model.save_pretrained(out_dir)
    processor.save_pretrained(out_dir)
    meta = {
        "base_model_id": base_model_id,
        "training": config.to_dict(),
        "lora": lora_settings.to_dict(),
        "history": history,
        "adapter_dir": str(out_dir),
        "dataset": config.dataset,
        "provenance_note": "LoRA adapter trained by SatQuery AI on the configured dataset.",
    }
    (out_dir / "training_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
