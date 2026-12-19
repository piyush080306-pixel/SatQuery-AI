"""Analysis history service.

Read-side helpers for the history API: listing analyses, fetching a single
analysis with its trace, and mapping ORM rows into API schemas. Kept separate
from :mod:`app.services.analysis_service` so that writes (analysis execution)
and reads (history browsing) stay independent.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.database import models
from app.database.repositories import AnalysisRepository, TraceRepository
from app.database.schemas import AnalysisRead, ExecutionTraceRead

logger = get_logger(__name__)


def _to_read(analysis: models.Analysis) -> AnalysisRead:
    return AnalysisRead.model_validate(analysis)


def list_history(db: Session, *, limit: int = 50, offset: int = 0,
                 task_type: str | None = None,
                 status: str | None = None) -> tuple[list[AnalysisRead], int]:
    repo = AnalysisRepository(db)
    rows = repo.list(limit=limit, offset=offset, task_type=task_type, status=status)
    total = repo.count()
    return [_to_read(r) for r in rows], total


def get_analysis(db: Session, analysis_id: str) -> AnalysisRead:
    analysis = AnalysisRepository(db).get(analysis_id)
    if analysis is None:
        raise NotFoundError(f"Analysis '{analysis_id}' not found.")
    return _to_read(analysis)


def get_analysis_by_execution(db: Session, execution_id: str) -> models.Analysis:
    analysis = AnalysisRepository(db).by_execution_id(execution_id)
    if analysis is None:
        raise NotFoundError(f"Execution '{execution_id}' not found.")
    return analysis


def get_trace(db: Session, execution_id: str) -> dict[str, Any]:
    """Return the observable execution trace for an execution id."""
    analysis = get_analysis_by_execution(db, execution_id)
    trace = TraceRepository(db).get_for_analysis(analysis.id)
    if trace is None:
        raise NotFoundError(f"No execution trace recorded for '{execution_id}'.")

    steps = trace.execution_steps or []
    model_versions = {k: str(v) for k, v in (trace.model_versions or {}).items()}
    status = analysis.status
    warnings = list(trace.warnings or [])
    errors = list(trace.errors or [])

    payload = ExecutionTraceRead(
        execution_id=execution_id,
        task=analysis.task_type,
        steps=steps,
        selected_models=analysis.selected_models or [],
        model_versions=model_versions,
        status=status,  # type: ignore[arg-type]
        duration_ms=float(trace.execution_duration_ms) if trace.execution_duration_ms is not None else None,
        warnings=warnings,
        errors=errors,
    )
    return payload.model_dump(mode="json")


def get_execution_status(db: Session, execution_id: str) -> dict[str, Any]:
    analysis = get_analysis_by_execution(db, execution_id)
    return {
        "execution_id": execution_id,
        "analysis_id": analysis.id,
        "status": analysis.status,
        "task_type": analysis.task_type,
        "processing_duration_ms": analysis.processing_duration_ms,
        "created_at": analysis.created_at,
        "completed_at": analysis.completed_at,
    }


def delete_analysis(db: Session, analysis_id: str) -> bool:
    analysis = AnalysisRepository(db).get(analysis_id)
    if analysis is None:
        raise NotFoundError(f"Analysis '{analysis_id}' not found.")
    db.delete(analysis)
    db.flush()
    logger.info("analysis_deleted", analysis_id=analysis_id)
    return True
