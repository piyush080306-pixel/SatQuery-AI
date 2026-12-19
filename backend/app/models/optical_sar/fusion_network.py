"""Dual-encoder cross-attention optical-SAR fusion network.

Architecture::

    OPTICAL -> OpticalEncoder --\
                                 +--> CrossAttention --> FusionHead --> fused logits
    SAR     -> SAREncoder     --/

    OpticalEncoder --> OpticalHead --> optical-only logits
    SAREncoder     --> SARHead     --> sar-only logits

The fused output is produced by the *trained* fusion network, not by combining
the independent heads post-hoc. The independent heads exist only so the API can
report per-modality evidence alongside the joint prediction.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.config import settings
from app.core.logging import get_logger
from app.models.base_model import BaseRemoteSensingModel, ModelMetadata, ModelOutput
from app.models.optical_sar.optical_encoder import normalise_optical
from app.models.optical_sar.sar_encoder import normalise_sar

logger = get_logger(__name__)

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

LAND_COVER_CLASSES = [
    "background", "water", "built-up", "vegetation", "bare-soil", "cropland",
]


if _HAVE_TORCH:
    from app.models.optical_sar.cross_attention import CrossAttentionBlock
    from app.models.optical_sar.optical_encoder import OpticalEncoder
    from app.models.optical_sar.sar_encoder import SAREncoder

    class FusionHead(nn.Module):
        def __init__(self, in_dim: int, num_classes: int) -> None:
            super().__init__()
            self.conv = nn.Sequential(
                nn.Conv2d(in_dim, 128, 3, padding=1, bias=False),
                nn.BatchNorm2d(128), nn.ReLU(inplace=True),
                nn.Conv2d(128, 64, 3, padding=1, bias=False),
                nn.BatchNorm2d(64), nn.ReLU(inplace=True),
            )
            self.classifier = nn.Conv2d(64, num_classes, 1)

        def forward(self, x, out_size):
            x = F.interpolate(x, size=out_size, mode="bilinear", align_corners=False)
            return self.classifier(self.conv(x))

    class OpticalSARFusionNet(nn.Module):
        def __init__(self, optical_channels: int = 3, sar_channels: int = 1,
                     embed_dim: int = 128, num_classes: int = len(LAND_COVER_CLASSES)) -> None:
            super().__init__()
            self.optical_channels = optical_channels
            self.sar_channels = sar_channels
            self.embed_dim = embed_dim
            self.num_classes = num_classes
            self.optical_encoder = OpticalEncoder(optical_channels, embed_dim)
            self.sar_encoder = SAREncoder(sar_channels, embed_dim)
            self.cross_attention = CrossAttentionBlock(embed_dim, num_heads=4)
            self.fusion_head = FusionHead(embed_dim * 2, num_classes)
            self.optical_head = FusionHead(embed_dim, num_classes)
            self.sar_head = FusionHead(embed_dim, num_classes)

        def forward(self, optical, sar):
            of = self.optical_encoder(optical)
            sf = self.sar_encoder(sar)
            out_size = optical.shape[-2:]
            fused_feat = self.cross_attention(of["p3"], sf["p3"])
            return {
                "fused": self.fusion_head(fused_feat, out_size),
                "optical": self.optical_head(of["p3"], out_size),
                "sar": self.sar_head(sf["p3"], out_size),
            }
else:  # pragma: no cover
    class OpticalSARFusionNet:  # type: ignore
        def __init__(self, *_, **__):
            raise ImportError("PyTorch is required for OpticalSARFusionNet")


class OpticalSARFusionModel(BaseRemoteSensingModel):
    """Registry adapter for the dual-encoder cross-attention fusion network."""

    def __init__(self) -> None:
        super().__init__(
            ModelMetadata(
                name="DualEncoder-FusionNet",
                version="0.6-fusion",
                model_type="Optical-SAR Fusion",
                supported_modalities=["OPTICAL", "SAR"],
                supported_tasks=["OPTICAL_SAR_FUSION"],
                checkpoint_path=settings.OPTICAL_SAR_CHECKPOINT,
                device=settings.MODEL_DEVICE,
                description=(
                    "Dual-encoder cross-attention network for joint optical-SAR "
                    "analysis. Fused output comes from the trained fusion head. "
                    "Requires a trained checkpoint."
                ),
                provenance={"architecture": "OpticalSARFusionNet", "requires_trained_checkpoint": True},
                license="Project-internal",
            )
        )
        self._model: Any = None
        self._checkpoint_meta: dict[str, Any] = {}

    def _check_availability(self) -> tuple[bool, str | None]:
        if not _HAVE_TORCH:
            return False, f"PyTorch is not installed ({_TORCH_ERROR})"
        ckpt = Path(self.metadata.checkpoint_path or "")
        if not ckpt.exists():
            return False, (
                f"no trained fusion checkpoint at '{ckpt}'. Train one with "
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
        from app.models.registry import resolve_device
        from app.training.checkpoint_manager import load_checkpoint

        state, meta = load_checkpoint(Path(self.metadata.checkpoint_path))
        arch = (meta or {}).get("architecture", {})
        model = OpticalSARFusionNet(
            optical_channels=int(arch.get("optical_channels", 3)),
            sar_channels=int(arch.get("sar_channels", 1)),
            embed_dim=int(arch.get("embed_dim", 128)),
            num_classes=int(arch.get("num_classes", len(LAND_COVER_CLASSES))),
        )
        model.load_state_dict(state)
        resolved = resolve_device(self.metadata.device)
        model.to(resolved).eval()
        self._model = model
        self._checkpoint_meta = meta or {}
        self.metadata.device = resolved
        self.metadata.provenance = {
            "architecture": "OpticalSARFusionNet",
            "checkpoint": self.metadata.checkpoint_path,
            **(meta or {}),
        }

    def _unload_impl(self) -> None:
        self._model = None

    def _predict_impl(self, inputs: dict[str, Any]) -> ModelOutput:
        optical = normalise_optical(inputs["optical"], self._model.optical_channels)
        sar = normalise_sar(inputs["sar"], self._model.sar_channels)

        if optical.shape[-2:] != sar.shape[-2:]:
            return ModelOutput(
                model_name=self.name, model_version=self.metadata.version,
                task="OPTICAL_SAR_FUSION", status="FAILED",
                errors=[f"Aligned optical/SAR shapes differ: {optical.shape} vs {sar.shape}"],
            )

        with torch.inference_mode():
            to = torch.from_numpy(optical).unsqueeze(0).to(self.metadata.device)
            ts = torch.from_numpy(sar).unsqueeze(0).to(self.metadata.device)
            out = self._model(to, ts)
            fused_prob = torch.softmax(out["fused"], dim=1)[0].cpu().numpy()
            optical_prob = torch.softmax(out["optical"], dim=1)[0].cpu().numpy()
            sar_prob = torch.softmax(out["sar"], dim=1)[0].cpu().numpy()

        classes = LAND_COVER_CLASSES[: fused_prob.shape[0]]
        fused_labels = fused_prob.argmax(0)
        class_fractions = {
            cls: round(float((fused_labels == i).mean()), 6) for i, cls in enumerate(classes)
        }
        # Confidence: mean max-class probability over all pixels (a genuine
        # softmax-derived quantity, not an invented number).
        confidence = round(float(fused_prob.max(0).mean()), 6)

        return ModelOutput(
            model_name=self.name,
            model_version=self.metadata.version,
            task="OPTICAL_SAR_FUSION",
            status="COMPLETED",
            data={
                "classes": classes,
                "class_fractions_fused": class_fractions,
                "confidence_definition": "mean per-pixel max softmax probability",
                "fused_probability_map": fused_prob,
                "optical_probability_map": optical_prob,
                "sar_probability_map": sar_prob,
                "fused_label_map": fused_labels.astype(np.uint8),
                "note": "Fused output is produced by the trained fusion head.",
            },
            confidence=confidence,
            confidence_basis="mean per-pixel max softmax probability (fused head)",
            evidence=[{
                "kind": "text",
                "label": "Dominant fused class",
                "detail": max(class_fractions, key=class_fractions.get) if class_fractions else "n/a",
            }],
            warnings=[],
        )
