"""Background analysis tasks.

Two execution paths share one implementation:

* **Celery** — when a broker is configured and reachable.
* **In-process fallback** — a :class:`concurrent.futures.ThreadPoolExecutor`
  used automatically when Celery/Redis are unavailable, so the API stays
  functional in local development.

Both paths update the :class:`app.database.models.Job` row so clients can poll
``GET /api/v1/executions/{id}`` for status regardless of which ran.
"""
from __future__ import annotations

import datetime as dt
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from sqlalchemy.orm import Session

from app.agents.controller import run_agent
from app.core.logging import get_logger
from app.database import models
from app.database.database import session_scope
from app.database.repositories import JobRepository

logger = get_logger(__name__)

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="satquery-worker")
_executor_lock = threading.Lock()


def _set_job_status(db: Session, job_id: str, *, status: str, progress: float,
                    message: str | None = None, analysis_id: str | None = None) -> None:
    job = JobRepository(db).get(job_id)
    if job is None:
        return
    job.status = status
    job.progress = progress
    job.message = message
    if analysis_id:
        job.analysis_id = analysis_id
    job.updated_at = dt.datetime.now(dt.timezone.utc)


def execute_agent_job(job_id: str, query: str, image_ids: list[str],
                      user_id: str | None = None) -> dict[str, Any]:
    """Run the agentic pipeline for a queued job and update the job row.

    Safe to call directly (in-process) or from a Celery worker.
    """
    with session_scope() as db:
        _set_job_status(db, job_id, status="RUNNING", progress=0.1,
                        message="agentic workflow started")
        db.commit()

    try:
        with session_scope() as db:
            decision = run_agent(db, query, image_ids, user_id=user_id)
            result = decision.result
            analysis_id = result.analysis_id if result else None
            status = result.status if result else "FAILED"
            db.commit()

        with session_scope() as db:
            _set_job_status(
                db, job_id,
                status="COMPLETED" if status in {"COMPLETED", "UNAVAILABLE"} else "FAILED",
                progress=1.0,
                message=f"analysis {status}",
                analysis_id=analysis_id,
            )
            db.commit()

        return {
            "job_id": job_id,
            "analysis_id": analysis_id,
            "status": status,
            "decision": decision.to_dict(),
        }
    except Exception as exc:  # pragma: no cover - defensive
        logger.error("agent_job_failed", job_id=job_id, error=str(exc))
        with session_scope() as db:
            _set_job_status(db, job_id, status="FAILED", progress=1.0,
                            message=str(exc))
            db.commit()
        raise


# --------------------------------------------------------------------------- #
# Celery task registration
# --------------------------------------------------------------------------- #
try:  # pragma: no cover - optional dependency
    from app.workers.celery_app import celery_app

    if celery_app is not None:

        @celery_app.task(name="satquery.run_agent_job", bind=True)
        def run_agent_job_task(self, job_id: str, query: str,
                               image_ids: list[str],
                               user_id: str | None = None) -> dict[str, Any]:
            return execute_agent_job(job_id, query, image_ids, user_id)

    else:  # pragma: no cover
        run_agent_job_task = None  # type: ignore
except Exception as exc:  # pragma: no cover
    logger.warning("celery_task_registration_failed", error=str(exc))
    run_agent_job_task = None  # type: ignore


def enqueue_agent_job(job_id: str, query: str, image_ids: list[str],
                      user_id: str | None = None) -> dict[str, Any]:
    """Dispatch a job to Celery when possible, otherwise to the thread pool.

    Returns ``{"backend": "celery"|"thread", "task_id": str|None}``.
    """
    if run_agent_job_task is not None:
        try:
            async_result = run_agent_job_task.delay(job_id, query, image_ids, user_id)
            with session_scope() as db:
                job = JobRepository(db).get(job_id)
                if job is not None:
                    job.celery_task_id = async_result.id
                    db.commit()
            logger.info("job_enqueued_celery", job_id=job_id, task_id=async_result.id)
            return {"backend": "celery", "task_id": async_result.id}
        except Exception as exc:
            logger.warning("celery_dispatch_failed_falling_back", error=str(exc))

    _executor.submit(execute_agent_job, job_id, query, image_ids, user_id)
    logger.info("job_enqueued_thread", job_id=job_id)
    return {"backend": "thread", "task_id": None}
