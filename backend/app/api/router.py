"""Versioned API router aggregating all route modules under ``/api/v1``."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import (
    analysis,
    artifacts,
    auth,
    evaluation,
    health,
    history,
    models,
    query,
    reports,
    upload,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(upload.router)
api_router.include_router(analysis.router)
api_router.include_router(query.router)
api_router.include_router(models.router)
api_router.include_router(evaluation.router)
api_router.include_router(history.router)
api_router.include_router(reports.router)
api_router.include_router(artifacts.router)
