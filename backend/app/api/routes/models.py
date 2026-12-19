"""Model registry management endpoints."""
from __future__ import annotations

from fastapi import APIRouter, status

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.database.repositories import ModelRegistryRepository
from app.database.schemas import ModelInfo, ModelStatusResponse
from app.dependencies import DbSession
from app.models.registry import get_registry

logger = get_logger(__name__)

router = APIRouter(prefix="/models", tags=["models"])


def _merged_info(entry, registry) -> ModelInfo:
    model = registry.get(entry.model_name)
    available = model.is_available() if model else entry.availability_status == "AVAILABLE"
    loaded = bool(model and model.status.value == "LOADED")
    load_error = model.load_error if model else None
    return ModelInfo(
        id=entry.id,
        model_name=entry.model_name,
        model_type=entry.model_type,
        model_version=entry.model_version,
        checkpoint_path=entry.checkpoint_path,
        supported_modalities=entry.supported_modalities or [],
        supported_tasks=entry.supported_tasks or [],
        availability_status="AVAILABLE" if available else "UNAVAILABLE",
        device=model.metadata.device if model else entry.device,
        description=model.metadata.description if model else entry.description,
        provenance=model.metadata.provenance if model else entry.provenance,
        loaded=loaded,
        load_error=load_error,
    )


@router.get("", response_model=list[ModelInfo], summary="List registered models")
def list_models(db: DbSession) -> list[ModelInfo]:
    registry = get_registry()
    entries = ModelRegistryRepository(db).list()
    return [_merged_info(e, registry) for e in entries]


@router.get("/status", response_model=ModelStatusResponse, summary="Model availability status")
def model_status() -> ModelStatusResponse:
    status = get_registry().status()
    return ModelStatusResponse(**status)


@router.get("/{model_id}", response_model=ModelInfo, summary="Model metadata")
def get_model(model_id: str, db: DbSession) -> ModelInfo:
    repo = ModelRegistryRepository(db)
    entry = repo.get(model_id) or repo.get_by_name(model_id)
    if entry is None:
        raise NotFoundError(f"Model '{model_id}' not found.")
    return _merged_info(entry, get_registry())


@router.post("/{model_id}/load", status_code=status.HTTP_200_OK,
             summary="Explicitly load a model into memory")
def load_model(model_id: str, db: DbSession) -> dict:
    registry = get_registry()
    model = registry.get(model_id)
    if model is None:
        repo = ModelRegistryRepository(db)
        entry = repo.get(model_id) or repo.get_by_name(model_id)
        if entry is None:
            raise NotFoundError(f"Model '{model_id}' not found.")
        model = registry.get(entry.model_name)
    if model is None:
        raise NotFoundError(f"Model '{model_id}' is not registered in the runtime registry.")
    model.load()
    return {"model": model.name, "status": model.status.value, "loaded": True}


@router.post("/{model_id}/unload", status_code=status.HTTP_200_OK,
             summary="Unload a model to free memory")
def unload_model(model_id: str) -> dict:
    registry = get_registry()
    registry.unload(model_id)
    return {"model": model_id, "unloaded": True}
