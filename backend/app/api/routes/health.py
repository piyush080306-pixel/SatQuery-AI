"""Health and readiness endpoints."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter

from app.config import settings
from app.core.logging import get_logger
from app.database.database import check_database
from app.database.schemas import HealthResponse
from app.models.registry import device_info, get_registry

logger = get_logger(__name__)

router = APIRouter(tags=["health"])


def _redis_status() -> dict:
    try:
        import redis  # type: ignore

        client = redis.Redis.from_url(settings.REDIS_URL, socket_connect_timeout=1.5)
        client.ping()
        return {"available": True, "url": settings.REDIS_URL}
    except Exception as exc:
        return {"available": False, "url": settings.REDIS_URL, "detail": str(exc)}


@router.get("/health", response_model=HealthResponse, summary="Backend health")
def health() -> HealthResponse:
    db_ok, db_detail = check_database()
    redis_info = _redis_status()

    registry = get_registry()
    status = registry.status()

    overall = "ok" if db_ok else "degraded"
    return HealthResponse(
        status=overall,  # type: ignore[arg-type]
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        database={"available": db_ok, "backend": "sqlite" if settings.is_sqlite else "postgres",
                  "detail": db_detail},
        redis=redis_info,
        gpu=device_info(),
        models={
            "total": status["total"],
            "available": status["available"],
            "unavailable": status["unavailable"],
            "loaded": status["loaded"],
        },
        timestamp=dt.datetime.now(dt.timezone.utc),
    )
