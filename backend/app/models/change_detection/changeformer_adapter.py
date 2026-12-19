"""ChangeFormer adapter (advanced alternative to Siamese U-Net).

ChangeFormer is a transformer-based bi-temporal change detector. This adapter
is intentionally explicit: the architecture is **not** bundled with the
project (its reference implementation carries its own dependencies and
licensing). The adapter therefore reports UNAVAILABLE unless the operator
provides both a trained checkpoint *and* an importable implementation module.

This is the honest behaviour required by the project rules: an unavailable
specialist is surfaced as unavailable, never simulated.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from app.config import settings
from app.core.logging import get_logger
from app.models.base_model import BaseRemoteSensingModel, ModelMetadata, ModelOutput

logger = get_logger(__name__)

# Operators may drop a module named ``changeformer_impl`` on the path that
# exposes ``build_changeformer(**architecture) -> nn.Module`` taking two inputs
# and returning a single-channel change-logit tensor (B, 1, H, W), or a mapping
# containing that tensor under ``change_logits`` or ``logits``.
_IMPL_MODULE = "changeformer_impl"


class ChangeFormerAdapter(BaseRemoteSensingModel):
    """Optional transformer-based change detector."""

    def __init__(self) -> None:
        super().__init__(
            ModelMetadata(
                name="ChangeFormer",
                version="0.7-alt",
                model_type="Change Detection",
                supported_modalities=["OPTICAL", "MULTISPECTRAL"],
                supported_tasks=["BI_TEMPORAL_CHANGE"],
                checkpoint_path=str(Path(settings.CHECKPOINTS_DIR) / "change_detection" / "changeformer.pt"),
                device=settings.MODEL_DEVICE,
                description=(
                    "Transformer-based change detection alternative. Not bundled: "
                    "requires an operator-supplied implementation module and a trained "
                    "checkpoint. Reports UNAVAILABLE otherwise."
                ),
                provenance={"bundled": False, "implementation_module": _IMPL_MODULE},
                license="See upstream ChangeFormer licence",
            )
        )
        self._model: Any = None
        self._torch: Any = None
        self._architecture: dict[str, Any] = {}

    def _check_availability(self) -> tuple[bool, str | None]:
        try:
            import importlib

            importlib.import_module(_IMPL_MODULE)
        except ImportError as exc:
            return False, (
                f"ChangeFormer implementation module '{_IMPL_MODULE}' is not available: {exc}"
            )
        ckpt = Path(self.metadata.checkpoint_path or "")
        if not ckpt.exists():
            return False, f"no trained ChangeFormer checkpoint at '{ckpt}'"
        return True, None

    def _load_impl(self) -> None:
        import importlib
        import torch

        impl = importlib.import_module(_IMPL_MODULE)
        state, meta = _load_state(self.metadata.checkpoint_path)
        self._architecture = (meta or {}).get("architecture", {})
        self._model = impl.build_changeformer(**self._architecture)
        self._model.load_state_dict(state)
        from app.models.registry import resolve_device

        device = resolve_device(self.metadata.device)
        self._model.to(device).eval()
        self._torch = torch
        self.metadata.device = device
        self.metadata.provenance = {
            "architecture": "ChangeFormer",
            "checkpoint": self.metadata.checkpoint_path,
            **(meta or {}),
        }

    def _unload_impl(self) -> None:
        self._model = None
        self._torch = None

    def _predict_impl(self, inputs: dict[str, Any]) -> ModelOutput:
        import numpy as np

        from app.config import settings
        from app.models.change_detection.siamese_unet import _match_channels

        arr_a = np.asarray(inputs["image_a"], dtype=np.float32)
        arr_b = np.asarray(inputs["image_b"], dtype=np.float32)
        threshold = float(inputs.get("threshold", settings.DEFAULT_CHANGE_THRESHOLD))
        if arr_a.shape != arr_b.shape:
            return ModelOutput(
                model_name=self.name,
                model_version=self.metadata.version,
                task="BI_TEMPORAL_CHANGE",
                status="FAILED",
                errors=[f"Aligned image shapes differ: {arr_a.shape} vs {arr_b.shape}"],
            )
        if arr_a.ndim not in (2, 3):
            return ModelOutput(
                model_name=self.name,
                model_version=self.metadata.version,
                task="BI_TEMPORAL_CHANGE",
                status="FAILED",
                errors=[f"Expected 2D or (C,H,W) image arrays; received shape {arr_a.shape}"],
            )

        channels = int(
            getattr(self._model, "in_channels", self._architecture.get("in_channels", 3))
        )
        arr_a = _match_channels(arr_a, channels)
        arr_b = _match_channels(arr_b, channels)
        torch = self._torch
        with torch.inference_mode():
            ta = torch.from_numpy(arr_a).unsqueeze(0).to(self.metadata.device)
            tb = torch.from_numpy(arr_b).unsqueeze(0).to(self.metadata.device)
            raw_output = self._model(ta, tb)
            if isinstance(raw_output, dict):
                logits = raw_output.get("change_logits", raw_output.get("logits"))
            elif isinstance(raw_output, (tuple, list)):
                logits = raw_output[0] if raw_output else None
            else:
                logits = raw_output
            if not isinstance(logits, torch.Tensor):
                return ModelOutput(
                    model_name=self.name,
                    model_version=self.metadata.version,
                    task="BI_TEMPORAL_CHANGE",
                    status="FAILED",
                    errors=[
                        "ChangeFormer implementation must return a tensor or a mapping "
                        "with a 'change_logits'/'logits' tensor."
                    ],
                )
            if logits.ndim == 3:
                logits = logits.unsqueeze(1)
            if logits.ndim != 4 or logits.shape[0] != 1 or logits.shape[1] != 1:
                return ModelOutput(
                    model_name=self.name,
                    model_version=self.metadata.version,
                    task="BI_TEMPORAL_CHANGE",
                    status="FAILED",
                    errors=[
                        "ChangeFormer logits must have shape (1, 1, H, W) or (1, H, W); "
                        f"received {tuple(logits.shape)}."
                    ],
                )
            if logits.shape[-2:] != arr_a.shape[-2:]:
                logits = torch.nn.functional.interpolate(
                    logits, size=arr_a.shape[-2:], mode="bilinear", align_corners=False
                )
            probs = torch.sigmoid(logits)[0, 0].cpu().numpy()

        mask = (probs >= threshold).astype(np.uint8)
        valid = np.isfinite(probs)
        valid_pixels = int(valid.sum())
        changed_pixels = int(mask.sum())
        change_fraction = changed_pixels / valid_pixels if valid_pixels else 0.0
        mean_probability = float(probs[valid].mean()) if valid_pixels else None
        return ModelOutput(
            model_name=self.name,
            model_version=self.metadata.version,
            task="BI_TEMPORAL_CHANGE",
            status="COMPLETED",
            data={
                "change_detected": bool(changed_pixels),
                "threshold": threshold,
                "changed_pixels": changed_pixels,
                "valid_pixels": valid_pixels,
                "change_fraction_of_valid": round(change_fraction, 6),
                "change_percentage_of_valid": round(change_fraction * 100, 4),
                "mean_change_probability": (
                    round(mean_probability, 6) if mean_probability is not None else None
                ),
                "probability_map": probs,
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


def _load_state(path: str | None):
    from app.training.checkpoint_manager import load_checkpoint

    if not path:
        return {}, {}
    return load_checkpoint(Path(path))
