"""Siamese U-Net change detection.

Contains:

* :class:`SiameseUNet` — a genuine PyTorch Siamese U-Net with a shared-weight
  encoder, a feature-difference fusion block and a U-Net decoder that emits a
  single-channel change logit map.
* :class:`SiameseUNetChangeDetector` — the registry adapter that loads a
  *trained* checkpoint and runs inference.

The adapter refuses to run without a checkpoint. It never fabricates a change
map. Checkpoint provenance (dataset, epochs, metrics) is stored alongside the
weights by :mod:`app.training.checkpoint_manager` and surfaced through
``get_metadata()``.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.config import settings
from app.core.logging import get_logger
from app.models.base_model import BaseRemoteSensingModel, ModelMetadata, ModelOutput

logger = get_logger(__name__)

_TORCH_ERROR: str | None = None
try:  # pragma: no cover
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    _HAVE_TORCH = True
except Exception as exc:  # pragma: no cover
    torch = None  # type: ignore
    nn = None  # type: ignore
    F = None  # type: ignore
    _HAVE_TORCH = False
    _TORCH_ERROR = str(exc)


if _HAVE_TORCH:

    class DoubleConv(nn.Module):
        def __init__(self, in_ch: int, out_ch: int) -> None:
            super().__init__()
            self.block = nn.Sequential(
                nn.Conv2d(in_ch, out_ch, 3, padding=1, bias=False),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
                nn.Conv2d(out_ch, out_ch, 3, padding=1, bias=False),
                nn.BatchNorm2d(out_ch),
                nn.ReLU(inplace=True),
            )

        def forward(self, x):
            return self.block(x)

    class SiameseUNet(nn.Module):
        """Shared-encoder Siamese U-Net for bi-temporal change detection.

        Input : two tensors ``a`` and ``b`` of shape (N, C, H, W).
        Output: logits of shape (N, 1, H, W). Apply sigmoid for probabilities.
        """

        def __init__(self, in_channels: int = 3, base_channels: int = 32,
                     depth: int = 4, use_difference: bool = True) -> None:
            super().__init__()
            self.in_channels = in_channels
            self.base_channels = base_channels
            self.depth = depth
            self.use_difference = use_difference

            # --- Shared encoder ---
            self.encoders = nn.ModuleList()
            ch = in_channels
            for level in range(depth):
                out_ch = base_channels * (2 ** level)
                self.encoders.append(DoubleConv(ch, out_ch))
                ch = out_ch
            self.pool = nn.MaxPool2d(2)

            # --- Bottleneck (operates on the fused difference) ---
            bottleneck_ch = base_channels * (2 ** depth)
            self.bottleneck = DoubleConv(base_channels * (2 ** (depth - 1)) * (2 if use_difference else 1),
                                         bottleneck_ch)

            # --- Decoder ---
            self.upconvs = nn.ModuleList()
            self.decoders = nn.ModuleList()
            for level in reversed(range(depth)):
                skip_ch = base_channels * (2 ** level)
                up_in = base_channels * (2 ** (level + 1))
                self.upconvs.append(nn.ConvTranspose2d(up_in, skip_ch, 2, stride=2))
                self.decoders.append(DoubleConv(skip_ch * 2, skip_ch))

            self.head = nn.Conv2d(base_channels, 1, 1)

        def _encode(self, x):
            feats = []
            for level, enc in enumerate(self.encoders):
                x = enc(x)
                feats.append(x)
                if level < self.depth - 1:
                    x = self.pool(x)
            return feats

        def forward(self, a, b):
            fa = self._encode(a)
            fb = self._encode(b)

            if self.use_difference:
                fused = [torch.abs(x - y) for x, y in zip(fa, fb)]
                deep = torch.cat([fa[-1], fb[-1]], dim=1)
            else:
                fused = [torch.cat([x, y], dim=1) for x, y in zip(fa, fb)]
                deep = torch.cat([fa[-1], fb[-1]], dim=1)

            x = self.bottleneck(deep)
            for i, (up, dec) in enumerate(zip(self.upconvs, self.decoders)):
                skip = fused[self.depth - 1 - i]
                x = up(x)
                if x.shape[-2:] != skip.shape[-2:]:
                    x = F.interpolate(x, size=skip.shape[-2:], mode="bilinear", align_corners=False)
                x = dec(torch.cat([x, skip], dim=1))
            return self.head(x)

else:  # pragma: no cover
    class SiameseUNet:  # type: ignore
        def __init__(self, *_, **__):
            raise ImportError(f"PyTorch is required for SiameseUNet ({_TORCH_ERROR})")


class SiameseUNetChangeDetector(BaseRemoteSensingModel):
    """Registry adapter around :class:`SiameseUNet`."""

    def __init__(self) -> None:
        super().__init__(
            ModelMetadata(
                name="Siamese-U-Net",
                version="0.8-cd",
                model_type="Change Detection",
                supported_modalities=["OPTICAL", "MULTISPECTRAL", "SAR"],
                supported_tasks=["BI_TEMPORAL_CHANGE"],
                checkpoint_path=settings.CHANGE_DETECTION_CHECKPOINT,
                device=settings.MODEL_DEVICE,
                description=(
                    "Siamese U-Net with a shared-weight encoder. Produces a pixel-level "
                    "change probability map. Requires a trained checkpoint."
                ),
                provenance={"architecture": "SiameseUNet", "requires_trained_checkpoint": True},
                license="Project-internal",
            )
        )
        self._model: Any = None
        self._checkpoint_meta: dict[str, Any] = {}

    # --- Availability ------------------------------------------------------
    def _check_availability(self) -> tuple[bool, str | None]:
        if not _HAVE_TORCH:
            return False, f"PyTorch is not installed ({_TORCH_ERROR})"
        ckpt = Path(self.metadata.checkpoint_path or "")
        if not ckpt.exists():
            return False, (
                f"no trained checkpoint at '{ckpt}'. Train one with "
                "scripts/train_models.py (or scripts/smoke_test.py for a dev checkpoint)."
            )
        from app.training.checkpoint_manager import read_metadata

        checkpoint_meta = read_metadata(ckpt)
        if checkpoint_meta:
            dataset = checkpoint_meta.get("dataset") or checkpoint_meta.get(
                "training", {}
            ).get("dataset")
            checkpoint_meta["quality_status"] = (
                "EXPERIMENTAL_SYNTHETIC"
                if isinstance(dataset, str) and dataset.startswith("synthetic")
                else "UNVERIFIED"
            )
            self.metadata.provenance = {
                **self.metadata.provenance,
                **checkpoint_meta,
            }
        return True, None

    def _load_impl(self) -> None:
        from app.training.checkpoint_manager import load_checkpoint

        ckpt = Path(self.metadata.checkpoint_path)
        state, meta = load_checkpoint(ckpt)
        arch = meta.get("architecture", {}) if meta else {}
        model = SiameseUNet(
            in_channels=int(arch.get("in_channels", 3)),
            base_channels=int(arch.get("base_channels", 32)),
            depth=int(arch.get("depth", 4)),
        )
        model.load_state_dict(state)
        device = self.metadata.device
        from app.models.registry import resolve_device

        resolved = resolve_device(device)
        model.to(resolved).eval()
        self._model = model
        self._checkpoint_meta = meta or {}
        self.metadata.device = resolved
        self.metadata.provenance = {
            "architecture": "SiameseUNet",
            "checkpoint": str(ckpt),
            **(meta or {}),
        }

    def _unload_impl(self) -> None:
        self._model = None

    # --- Inference ---------------------------------------------------------
    def _predict_impl(self, inputs: dict[str, Any]) -> ModelOutput:
        """``inputs``: {'image_a': (C,H,W), 'image_b': (C,H,W), 'threshold': float}."""
        arr_a = np.asarray(inputs["image_a"], dtype=np.float32)
        arr_b = np.asarray(inputs["image_b"], dtype=np.float32)
        threshold = float(inputs.get("threshold", settings.DEFAULT_CHANGE_THRESHOLD))

        if arr_a.shape != arr_b.shape:
            return ModelOutput(
                model_name=self.name, model_version=self.metadata.version,
                task="BI_TEMPORAL_CHANGE", status="FAILED",
                errors=[f"Aligned image shapes differ: {arr_a.shape} vs {arr_b.shape}"],
            )

        channels = self._model.in_channels
        arr_a = _match_channels(arr_a, channels)
        arr_b = _match_channels(arr_b, channels)

        with torch.inference_mode():
            ta = torch.from_numpy(arr_a).unsqueeze(0).to(self.metadata.device)
            tb = torch.from_numpy(arr_b).unsqueeze(0).to(self.metadata.device)
            logits = self._model(ta, tb)
            probs = torch.sigmoid(logits)[0, 0].cpu().numpy()

        mask = (probs >= threshold).astype(np.uint8)
        valid = np.isfinite(probs)
        changed_pixels = int(mask.sum())
        valid_pixels = int(valid.sum())
        change_fraction = changed_pixels / valid_pixels if valid_pixels else 0.0

        # Only aggregate probability over pixels the model actually scored.
        mean_prob = float(probs[valid].mean()) if valid_pixels else None

        return ModelOutput(
            model_name=self.name,
            model_version=self.metadata.version,
            task="BI_TEMPORAL_CHANGE",
            status="COMPLETED",
            data={
                "change_detected": bool(changed_pixels > 0),
                "threshold": threshold,
                "changed_pixels": changed_pixels,
                "valid_pixels": valid_pixels,
                "change_fraction_of_valid": round(change_fraction, 6),
                "change_percentage_of_valid": round(change_fraction * 100, 4),
                "mean_change_probability": round(mean_prob, 6) if mean_prob is not None else None,
                "probability_map": probs,      # consumed by the evidence layer
                "change_mask": mask,
                "semantic_classes": None,
                "semantic_note": (
                    "Pixel-level change only. No semantic land-cover transition is "
                    "claimed because no trained semantic classifier is attached."
                ),
            },
            confidence=None,
            confidence_basis=(
                "pixel probability map available; aggregate confidence is not a "
                "calibrated scalar, so null is reported"
            ),
            warnings=[
                "Semantic change categories are not produced (pixel-level model only).",
                "Absolute area is computed only when spatial resolution is known.",
            ],
        )


def _match_channels(arr: np.ndarray, channels: int) -> np.ndarray:
    """Coerce (H,W), (C,H,W) to exactly ``channels`` channels."""
    if arr.ndim == 2:
        arr = arr[None, :, :]
    if arr.shape[0] == channels:
        return arr
    if arr.shape[0] > channels:
        return arr[:channels]
    reps = int(np.ceil(channels / arr.shape[0]))
    return np.tile(arr, (reps, 1, 1))[:channels]
