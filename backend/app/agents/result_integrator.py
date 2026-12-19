"""Result integrator.

Combines the outputs of the executed tools into a single, structured
:class:`AnalysisResult`. It never adds claims that a model did not produce: the
answer text, evidence and confidence all originate from model outputs.
"""
from __future__ import annotations

from typing import Any

from app.database.schemas import AnalysisResult, EvidenceItem, ExecutionStep, ExecutionTraceRead
from app.models.base_model import ModelOutput


def _step_from_dict(step: dict[str, Any]) -> ExecutionStep:
    return ExecutionStep(
        tool=step.get("tool", "unknown"),
        status=step.get("status", "COMPLETED"),
        detail=step.get("detail"),
        duration_ms=step.get("duration_ms"),
        started_at=step.get("started_at"),
        warnings=step.get("warnings") or [],
    )


def build_trace_schema(trace_dict: dict[str, Any]) -> ExecutionTraceRead:
    return ExecutionTraceRead(
        execution_id=trace_dict["execution_id"],
        task=trace_dict.get("task", "UNKNOWN"),
        steps=[_step_from_dict(s) for s in trace_dict.get("steps", [])],
        selected_models=trace_dict.get("selected_models", []),
        model_versions=trace_dict.get("model_versions", {}),
        status=trace_dict.get("status", "COMPLETED"),
        duration_ms=trace_dict.get("duration_ms"),
        warnings=trace_dict.get("warnings", []),
        errors=trace_dict.get("errors", []),
    )


def integrate(
    *,
    task: str,
    trace_dict: dict[str, Any],
    model_outputs: list[ModelOutput],
    query: str | None = None,
    answer: str | None = None,
    evidence: list[dict[str, Any]] | None = None,
    data: dict[str, Any] | None = None,
    confidence: float | None = None,
    confidence_basis: str | None = None,
    warnings: list[str] | None = None,
    errors: list[str] | None = None,
    processing_duration_ms: int | None = None,
    analysis_id: str | None = None,
    status: str = "COMPLETED",
) -> AnalysisResult:
    """Assemble the final result object."""
    merged_warnings: list[str] = list(warnings or [])
    merged_errors: list[str] = list(errors or [])
    merged_evidence: list[EvidenceItem] = []

    for ev in evidence or []:
        merged_evidence.append(EvidenceItem(**ev) if isinstance(ev, dict) else ev)

    for output in model_outputs:
        merged_warnings.extend(w for w in output.warnings if w not in merged_warnings)
        merged_errors.extend(e for e in output.errors if e not in merged_errors)

    # Deduplicate while preserving order.
    seen = set()
    unique_warnings = []
    for w in merged_warnings:
        if w not in seen:
            unique_warnings.append(w)
            seen.add(w)

    if answer is None:
        for output in model_outputs:
            candidate = (output.data or {}).get("answer") or (output.data or {}).get("caption")
            if candidate:
                answer = candidate
                break

    return AnalysisResult(
        analysis_id=analysis_id,
        execution_id=trace_dict.get("execution_id"),
        task=task,
        status=status,  # type: ignore[arg-type]
        query=query,
        answer=answer,
        model=" · ".join(trace_dict.get("selected_models", [])),
        selected_models=trace_dict.get("selected_models", []),
        model_versions=trace_dict.get("model_versions", {}),
        confidence=confidence,
        confidence_basis=confidence_basis,
        evidence=merged_evidence,
        data=data or {},
        warnings=unique_warnings,
        errors=merged_errors,
        processing_duration_ms=processing_duration_ms,
        trace=build_trace_schema(trace_dict),
    )
