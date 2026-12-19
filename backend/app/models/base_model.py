"""Common model interface for every specialist remote-sensing model.

Every model in the registry subclasses :class:`BaseRemoteSensingModel` and
implements :meth:`load` and :meth:`predict`. Models are *lazy*: construction
is cheap and does no I/O; heavy weights are only materialised by an explicit
:meth:`load` call.

A model that cannot be loaded (missing dependency, missing checkpoint,
unsupported hardware) must report :attr:`ModelStatus.UNAVAILABLE` via
:meth:`is_available` and raise :class:`ModelUnavailableError` from
:meth:`predict`. It must **never** fabricate an output.
"""
from __future__ import annotations

import abc
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np

from app.core.exceptions import ModelUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)


class ModelStatus(str, Enum):
    NOT_LOADED = "NOT_LOADED"
    LOADED = "LOADED"
    UNAVAILABLE = "UNAVAILABLE"
    ERROR = "ERROR"


class TaskType(str, Enum):
    SINGLE_IMAGE_VQA = "SINGLE_IMAGE_VQA"
    IMAGE_CAPTIONING = "IMAGE_CAPTIONING"
    TEXT_GROUNDED_DETECTION = "TEXT_GROUNDED_DETECTION"
    BI_TEMPORAL_CHANGE = "BI_TEMPORAL_CHANGE"
    OPTICAL_SAR_FUSION = "OPTICAL_SAR_FUSION"


@dataclass
class ModelMetadata:
    name: str
    version: str
    model_type: str
    supported_modalities: list[str]
    supported_tasks: list[str]
    checkpoint_path: str | None = None
    device: str = "auto"
    description: str = ""
    provenance: dict[str, Any] = field(default_factory=dict)
    license: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_name": self.name,
            "model_version": self.version,
            "model_type": self.model_type,
            "supported_modalities": self.supported_modalities,
            "supported_tasks": self.supported_tasks,
            "checkpoint_path": self.checkpoint_path,
            "device": self.device,
            "description": self.description,
            "provenance": self.provenance,
            "license": self.license,
        }


@dataclass
class ModelOutput:
    """Structured, honest output from a specialist model."""

    model_name: str
    model_version: str
    task: str
    status: str = "COMPLETED"          # COMPLETED | UNAVAILABLE | FAILED
    data: dict[str, Any] = field(default_factory=dict)
    confidence: float | None = None     # only when genuinely available
    confidence_basis: str | None = None
    evidence: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    inference_ms: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model_name,
            "model_version": self.model_version,
            "task": self.task,
            "status": self.status,
            "data": self.data,
            "confidence": self.confidence,
            "confidence_basis": self.confidence_basis,
            "evidence": self.evidence,
            "warnings": self.warnings,
            "errors": self.errors,
            "inference_ms": self.inference_ms,
        }


class BaseRemoteSensingModel(abc.ABC):
    """Abstract base class shared by all specialist models."""

    def __init__(self, metadata: ModelMetadata) -> None:
        self._metadata = metadata
        self._status: ModelStatus = ModelStatus.NOT_LOADED
        self._load_error: str | None = None
        self._loaded_at: float | None = None
        self._last_used: float | None = None
        self._inference_count: int = 0

    # --- Metadata ----------------------------------------------------------
    @property
    def metadata(self) -> ModelMetadata:
        return self._metadata

    @property
    def name(self) -> str:
        return self._metadata.name

    @property
    def status(self) -> ModelStatus:
        return self._status

    @property
    def load_error(self) -> str | None:
        return self._load_error

    @property
    def inference_count(self) -> int:
        return self._inference_count

    @property
    def last_used(self) -> float | None:
        return self._last_used

    def get_metadata(self) -> dict[str, Any]:
        return {
            **self._metadata.to_dict(),
            "status": self._status.value,
            "loaded": self._status == ModelStatus.LOADED,
            "load_error": self._load_error,
            "inference_count": self._inference_count,
        }

    # --- Lifecycle ---------------------------------------------------------
    def is_available(self) -> bool:
        """Whether this model *can* be used (dependency + checkpoint present).

        Does not trigger loading.
        """
        available, reason = self._check_availability()
        self._load_error = None if available else reason
        return available

    def _check_availability(self) -> tuple[bool, str | None]:
        """Override in subclasses. Returns (available, reason_if_not)."""
        return True, None

    def load(self) -> None:
        """Materialise weights. Idempotent."""
        if self._status == ModelStatus.LOADED:
            return
        available, reason = self._check_availability()
        if not available:
            self._status = ModelStatus.UNAVAILABLE
            self._load_error = reason
            raise ModelUnavailableError(
                f"Model '{self.name}' is unavailable: {reason}",
                details={"model": self.name, "reason": reason},
            )
        try:
            self._load_impl()
            self._status = ModelStatus.LOADED
            self._load_error = None
            self._loaded_at = time.time()
            logger.info("model_loaded", model=self.name, device=self._metadata.device)
        except ModelUnavailableError:
            self._status = ModelStatus.UNAVAILABLE
            raise
        except Exception as exc:  # pragma: no cover
            self._status = ModelStatus.ERROR
            self._load_error = str(exc)
            logger.error("model_load_failed", model=self.name, error=str(exc))
            raise ModelUnavailableError(
                f"Model '{self.name}' failed to load: {exc}",
                details={"model": self.name, "reason": str(exc)},
            ) from exc

    def unload(self) -> None:
        """Release weights (used by the registry's idle-unload policy)."""
        try:
            self._unload_impl()
        except Exception as exc:  # pragma: no cover
            logger.warning("model_unload_error", model=self.name, error=str(exc))
        finally:
            self._status = ModelStatus.NOT_LOADED
            self._loaded_at = None

    # --- Inference ---------------------------------------------------------
    def predict(self, inputs: Any) -> ModelOutput:
        """Run inference. Loads lazily; raises if unavailable."""
        self.load()
        self._last_used = time.time()
        start = time.perf_counter()
        output = self._predict_impl(inputs)
        output.inference_ms = round((time.perf_counter() - start) * 1000, 2)
        self._inference_count += 1
        return output

    # --- Subclass hooks ----------------------------------------------------
    @abc.abstractmethod
    def _load_impl(self) -> None:
        """Load weights/resources. Raise on failure."""

    @abc.abstractmethod
    def _predict_impl(self, inputs: Any) -> ModelOutput:
        """Execute inference and return a structured output."""

    def _unload_impl(self) -> None:
        """Release resources. Default: no-op."""


def to_float32_chw(array: np.ndarray) -> np.ndarray:
    """Coerce an array to (C, H, W) float32."""
    arr = np.asarray(array)
    if arr.ndim == 2:
        arr = arr[None, :, :]
    return arr.astype(np.float32)
