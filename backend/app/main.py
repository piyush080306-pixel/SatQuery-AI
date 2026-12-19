"""FastAPI application factory.

Wires together configuration, logging, middleware, exception handlers,
rate limiting, the versioned API router and startup/shutdown hooks.

Run locally with::

    uvicorn app.main:app --reload --port 8000
"""
from __future__ import annotations

import datetime as dt
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.api.router import api_router
from app.config import settings
from app.core.exceptions import (
    SatQueryError,
    satquery_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestContextMiddleware
from app.database.database import init_db

configure_logging()
logger = get_logger(__name__)


# --------------------------------------------------------------------------- #
# Rate limiting (optional dependency)
# --------------------------------------------------------------------------- #
try:  # pragma: no cover - optional dependency
    from slowapi import Limiter, _rate_limit_exceeded_handler
    from slowapi.errors import RateLimitExceeded
    from slowapi.middleware import SlowAPIMiddleware
    from slowapi.util import get_remote_address

    _limiter = Limiter(key_func=get_remote_address, default_limits=[settings.RATE_LIMIT_DEFAULT])
    _HAVE_LIMITER = True
except Exception as exc:  # pragma: no cover
    _limiter = None
    _HAVE_LIMITER = False
    logger.warning("rate_limiter_unavailable", error=str(exc))


def _sync_registry_to_db() -> None:
    """Persist the runtime model registry into the ``model_registry`` table."""
    from app.database.database import session_scope
    from app.database.models import ModelRegistryEntry
    from app.database.repositories import ModelRegistryRepository
    from app.models.registry import get_registry

    registry = get_registry()
    try:
        with session_scope() as db:
            repo = ModelRegistryRepository(db)
            for model in registry.list_models():
                meta = model.metadata
                available = model.is_available()
                entry = ModelRegistryEntry(
                    model_name=meta.name,
                    model_type=meta.model_type,
                    model_version=meta.version,
                    checkpoint_path=meta.checkpoint_path,
                    supported_modalities=meta.supported_modalities,
                    supported_tasks=meta.supported_tasks,
                    availability_status="AVAILABLE" if available else "UNAVAILABLE",
                    device=meta.device,
                    description=meta.description,
                    provenance=meta.provenance,
                )
                repo.upsert(entry)
        logger.info("model_registry_synced", count=len(registry.list_models()))
    except Exception as exc:  # pragma: no cover - defensive
        logger.error("model_registry_sync_failed", error=str(exc))


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_directories()
    init_db()
    _sync_registry_to_db()
    logger.info("startup_complete", app=settings.APP_NAME, version=settings.APP_VERSION,
                environment=settings.ENVIRONMENT)
    yield
    logger.info("shutdown_complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Agentic vision-language intelligence platform for multimodal "
            "remote-sensing image analysis. Real inference only; unavailable "
            "models are reported as UNAVAILABLE, never simulated."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # --- Middleware (order matters: outermost first) --------------------- #
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex_value,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["x-request-id", "x-process-time-ms"],
    )
    app.add_middleware(RequestContextMiddleware)

    if _HAVE_LIMITER and settings.RATE_LIMIT_ENABLED:
        app.state.limiter = _limiter
        app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
        app.add_middleware(SlowAPIMiddleware)

    # --- Exception handlers --------------------------------------------- #
    app.add_exception_handler(SatQueryError, satquery_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # --- Routes ---------------------------------------------------------- #
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    @app.get("/health", include_in_schema=False)
    def root_health() -> JSONResponse:
        return JSONResponse({
            "status": "ok",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "api": settings.API_V1_PREFIX,
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        })

    return app


app = create_app()
