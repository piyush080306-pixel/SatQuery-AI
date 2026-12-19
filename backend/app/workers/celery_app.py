"""Celery application factory.

Background inference is optional: the API works without Redis by executing
jobs in-process (see :mod:`app.workers.analysis_tasks`). When ``REDIS_URL`` is
reachable the same tasks run on Celery workers instead.

Nothing here hard-codes a broker: everything comes from settings.
"""
from __future__ import annotations

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

try:  # pragma: no cover - optional dependency
    from celery import Celery

    _HAVE_CELERY = True
except Exception as exc:  # pragma: no cover
    Celery = None  # type: ignore
    _HAVE_CELERY = False
    _CELERY_ERROR = str(exc)


def create_celery() -> "Celery | None":
    """Build the Celery app, or return ``None`` when Celery is not installed."""
    if not _HAVE_CELERY:
        logger.warning("celery_unavailable", error=_CELERY_ERROR)
        return None

    app = Celery(
        "satquery",
        broker=settings.REDIS_URL,
        backend=settings.REDIS_URL,
    )
    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_time_limit=settings.INFERENCE_TIMEOUT_SECONDS * 4,
        task_soft_time_limit=settings.INFERENCE_TIMEOUT_SECONDS * 3,
        worker_max_tasks_per_child=16,
        broker_connection_retry_on_startup=True,
        task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    )
    logger.info("celery_configured", broker=settings.REDIS_URL)
    return app


celery_app = create_celery()
