"""Benchmark evaluation endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Query

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.database import models
from app.database.repositories import EvaluationRepository
from app.database.schemas import EvaluationResultRead, EvaluationRunRequest
from app.dependencies import DbSession
from app.evaluation.benchmark_runner import list_datasets, run_evaluation

logger = get_logger(__name__)

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.get("/datasets", summary="List benchmark datasets and their availability")
def datasets() -> list[dict]:
    return list_datasets()


@router.post("/run", summary="Execute a benchmark evaluation")
def run(payload: EvaluationRunRequest, db: DbSession) -> dict:
    result = run_evaluation(
        payload.dataset,
        payload.model_name,
        split=payload.split,
        limit=payload.limit,
        threshold=payload.threshold,
    )

    if result.get("status") == "COMPLETED":
        metrics = result.get("metrics") or {}
        rows = [
            models.EvaluationResult(
                dataset_name=payload.dataset,
                model_name=payload.model_name,
                metric_name=name,
                metric_value=float(value) if isinstance(value, (int, float)) else None,
                split_name=payload.split,
                details={"raw": value} if not isinstance(value, (int, float)) else {},
            )
            for name, value in metrics.items()
            if not isinstance(value, dict)
        ]
        if rows:
            EvaluationRepository(db).add_many(rows)
            db.commit()
    return result


@router.get("/results", response_model=list[EvaluationResultRead],
            summary="Retrieve evaluation results")
def list_results(
    db: DbSession,
    dataset: str | None = Query(None),
    model_name: str | None = Query(None),
    limit: int = Query(200, ge=1, le=2000),
) -> list[EvaluationResultRead]:
    rows = EvaluationRepository(db).list(dataset=dataset, model_name=model_name, limit=limit)
    return [EvaluationResultRead.model_validate(r) for r in rows]


@router.get("/results/{evaluation_id}", response_model=EvaluationResultRead,
            summary="Retrieve detailed metrics")
def get_result(evaluation_id: str, db: DbSession) -> EvaluationResultRead:
    row = db.get(models.EvaluationResult, evaluation_id)
    if row is None:
        raise NotFoundError(f"Evaluation result '{evaluation_id}' not found.")
    return EvaluationResultRead.model_validate(row)
