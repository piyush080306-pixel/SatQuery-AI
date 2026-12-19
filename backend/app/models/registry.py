"""Central AI model registry.

Responsibilities
----------------
* Register every specialist model behind the common interface.
* Resolve the compute device (auto/cpu/cuda/mps) with graceful fallback.
* Lazy-load models on demand and unload idle models to bound memory use.
* Expose availability/status to the API and keep the DB registry in sync.

The registry never loads all large checkpoints at once; ``load_all`` is only
used by the smoke test with an explicit allow-list.
"""
from __future__ import annotations

import threading
import time
from typing import Any

from app.config import settings
from app.core.logging import get_logger
from app.models.base_model import BaseRemoteSensingModel, ModelStatus

logger = get_logger(__name__)


def resolve_device(preference: str | None = None) -> str:
    """Resolve 'auto' to the best available torch device."""
    preference = (preference or settings.MODEL_DEVICE or "auto").lower()
    try:
        import torch
    except Exception:
        return "cpu"

    if preference == "cpu":
        return "cpu"
    if preference == "cuda" and torch.cuda.is_available() and settings.ENABLE_GPU:
        return "cuda"
    if preference == "mps" and getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    if preference == "auto":
        if settings.ENABLE_GPU and torch.cuda.is_available():
            return "cuda"
        mps = getattr(torch.backends, "mps", None)
        if settings.ENABLE_GPU and mps is not None and mps.is_available():
            return "mps"
        return "cpu"
    return "cpu"


def device_info() -> dict[str, Any]:
    """Describe the available compute hardware."""
    info: dict[str, Any] = {
        "torch_available": False,
        "cuda_available": False,
        "mps_available": False,
        "device_count": 0,
        "devices": [],
        "resolved_device": "cpu",
    }
    try:
        import torch

        info["torch_available"] = True
        info["torch_version"] = torch.__version__
        info["cuda_available"] = bool(torch.cuda.is_available()) and settings.ENABLE_GPU
        mps = getattr(torch.backends, "mps", None)
        info["mps_available"] = bool(mps is not None and mps.is_available()) and settings.ENABLE_GPU
        if info["cuda_available"]:
            info["device_count"] = torch.cuda.device_count()
            info["devices"] = [
                {"index": i, "name": torch.cuda.get_device_name(i),
                 "memory_gb": round(torch.cuda.get_device_properties(i).total_memory / 1e9, 1)}
                for i in range(torch.cuda.device_count())
            ]
    except Exception as exc:  # pragma: no cover
        info["error"] = str(exc)
    info["resolved_device"] = resolve_device()
    return info


class ModelRegistry:
    """Thread-safe registry of specialist models."""

    def __init__(self) -> None:
        self._models: dict[str, BaseRemoteSensingModel] = {}
        self._lock = threading.RLock()
        self._device = resolve_device()

    @property
    def device(self) -> str:
        return self._device

    def register(self, model: BaseRemoteSensingModel) -> None:
        with self._lock:
            self._models[model.name] = model
            logger.info("model_registered", model=model.name,
                        available=model.is_available())

    def register_many(self, models: list[BaseRemoteSensingModel]) -> None:
        for model in models:
            self.register(model)

    def get(self, name: str) -> BaseRemoteSensingModel | None:
        return self._models.get(name)

    def list_models(self) -> list[BaseRemoteSensingModel]:
        return list(self._models.values())

    def by_task(self, task: str, modality: str | None = None,
                available_only: bool = True) -> list[BaseRemoteSensingModel]:
        """Return models supporting ``task`` (optionally filtered by modality)."""
        out = []
        for model in self._models.values():
            meta = model.metadata
            if task not in meta.supported_tasks:
                continue
            if modality and modality != "UNKNOWN" and modality not in meta.supported_modalities:
                continue
            if available_only and not model.is_available():
                continue
            out.append(model)
        return out

    def best_for_task(self, task: str, modality: str | None = None) -> BaseRemoteSensingModel | None:
        """Pick a preferred model for a task (first registered wins)."""
        candidates = self.by_task(task, modality, available_only=True)
        return candidates[0] if candidates else None

    def load(self, name: str) -> BaseRemoteSensingModel:
        model = self.get(name)
        if model is None:
            from app.core.exceptions import ModelUnavailableError

            raise ModelUnavailableError(f"Unknown model '{name}'.", details={"model": name})
        model.load()
        return model

    def unload(self, name: str) -> None:
        model = self.get(name)
        if model is not None:
            model.unload()

    def unload_idle(self, idle_seconds: int | None = None) -> list[str]:
        """Unload models not used within the idle window."""
        idle_seconds = idle_seconds or settings.MODEL_IDLE_UNLOAD_SECONDS
        now = time.time()
        unloaded: list[str] = []
        with self._lock:
            for model in self._models.values():
                if model.status != ModelStatus.LOADED:
                    continue
                last = model.last_used or 0
                if now - last > idle_seconds:
                    model.unload()
                    unloaded.append(model.name)
        if unloaded:
            logger.info("models_unloaded_idle", models=unloaded)
        return unloaded

    def status(self) -> dict[str, Any]:
        models = self.list_models()
        available = [m for m in models if m.is_available()]
        loaded = [m for m in models if m.status == ModelStatus.LOADED]
        return {
            "device": device_info(),
            "total": len(models),
            "available": len(available),
            "unavailable": len(models) - len(available),
            "loaded": len(loaded),
            "models": [m.get_metadata() for m in models],
        }


_registry: ModelRegistry | None = None


def get_registry() -> ModelRegistry:
    """Return the process-wide model registry, building it on first use."""
    global _registry
    if _registry is None:
        _registry = ModelRegistry()
        _register_default_models(_registry)
    return _registry


def _register_default_models(registry: ModelRegistry) -> None:
    """Instantiate and register the specialist models.

    Imported lazily to keep module import time low and to avoid pulling in
    torch when only the geospatial engine is used.
    """
    from app.models.captioning.caption_model import RemoteSensingCaptioner
    from app.models.change_detection.changeformer_adapter import ChangeFormerAdapter
    from app.models.change_detection.siamese_unet import SiameseUNetChangeDetector
    from app.models.grounding.grounding_model import GeoGroundingModel
    from app.models.optical_sar.fusion_network import OpticalSARFusionModel
    from app.models.vqa.geochat_adapter import GeoChatVQA

    registry.register_many([
        GeoChatVQA(),
        RemoteSensingCaptioner(),
        GeoGroundingModel(),
        SiameseUNetChangeDetector(),
        ChangeFormerAdapter(),
        OpticalSARFusionModel(),
    ])
