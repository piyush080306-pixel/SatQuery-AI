"""Analysis history endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.database.schemas import AnalysisRead
from app.dependencies import DbSession
from app.services import history_service

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", summary="Retrieve analysis history")
def list_history(
    db: DbSession,
    task_type: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> dict:
    items, total = history_service.list_history(
        db, limit=limit, offset=offset, task_type=task_type, status=status
    )
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [i.model_dump(mode="json") for i in items],
    }


@router.get("/{analysis_id}", response_model=AnalysisRead, summary="Retrieve a particular analysis")
def get_analysis(analysis_id: str, db: DbSession) -> AnalysisRead:
    return history_service.get_analysis(db, analysis_id)
