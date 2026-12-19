"""Execution trace management.

Builds an auditable record of *observable* execution decisions only: which
tools ran, in what order, with what status and duration, which models were
selected and their versions. It deliberately does **not** record private
chain-of-thought or internal reasoning.
"""
from __future__ import annotations

import datetime as dt
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class TraceStep:
    tool: str
    status: str
    detail: str | None = None
    duration_ms: float | None = None
    started_at: str | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "tool": self.tool, "status": self.status, "detail": self.detail,
            "duration_ms": self.duration_ms, "started_at": self.started_at,
            "warnings": self.warnings,
        }


class ExecutionTrace:
    """Mutable trace for a single analysis run."""

    def __init__(self, task: str, execution_id: str | None = None) -> None:
        self.execution_id = execution_id or f"exec_{uuid.uuid4().hex[:16]}"
        self.task = task
        self.steps: list[TraceStep] = []
        self.selected_models: list[str] = []
        self.model_versions: dict[str, str] = {}
        self.warnings: list[str] = []
        self.errors: list[str] = []
        self.status = "RUNNING"
        self._start = time.perf_counter()
        self._pending: dict[str, float] = {}

    # --- Step lifecycle ----------------------------------------------------
    def begin(self, tool: str) -> None:
        self._pending[tool] = time.perf_counter()

    def complete(self, tool: str, detail: str | None = None,
                 warnings: list[str] | None = None) -> TraceStep:
        start = self._pending.pop(tool, None)
        duration = round((time.perf_counter() - start) * 1000, 2) if start else None
        step = TraceStep(
            tool=tool, status="COMPLETED", detail=detail, duration_ms=duration,
            started_at=dt.datetime.now(dt.timezone.utc).isoformat(),
            warnings=list(warnings or []),
        )
        self.steps.append(step)
        return step

    def fail(self, tool: str, error: str) -> TraceStep:
        start = self._pending.pop(tool, None)
        duration = round((time.perf_counter() - start) * 1000, 2) if start else None
        step = TraceStep(tool=tool, status="FAILED", detail=error, duration_ms=duration,
                         started_at=dt.datetime.now(dt.timezone.utc).isoformat())
        self.steps.append(step)
        self.errors.append(f"{tool}: {error}")
        return step

    def skip(self, tool: str, reason: str) -> TraceStep:
        step = TraceStep(tool=tool, status="SKIPPED", detail=reason,
                         started_at=dt.datetime.now(dt.timezone.utc).isoformat())
        self.steps.append(step)
        return step

    def mark_unavailable(self, tool: str, reason: str) -> TraceStep:
        step = TraceStep(tool=tool, status="UNAVAILABLE", detail=reason,
                         started_at=dt.datetime.now(dt.timezone.utc).isoformat())
        self.steps.append(step)
        self.warnings.append(f"{tool} unavailable: {reason}")
        return step

    # --- Model bookkeeping -------------------------------------------------
    def add_model(self, name: str, version: str | None = None) -> None:
        if name not in self.selected_models:
            self.selected_models.append(name)
        if version:
            self.model_versions[name] = version

    # --- Finalisation ------------------------------------------------------
    @property
    def duration_ms(self) -> float:
        return round((time.perf_counter() - self._start) * 1000, 2)

    def finalize(self, status: str = "COMPLETED") -> "ExecutionTrace":
        self.status = status
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "execution_id": self.execution_id,
            "task": self.task,
            "steps": [s.to_dict() for s in self.steps],
            "selected_models": self.selected_models,
            "model_versions": self.model_versions,
            "status": self.status,
            "duration_ms": self.duration_ms,
            "warnings": self.warnings,
            "errors": self.errors,
        }
