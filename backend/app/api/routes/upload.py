"""Satellite image upload, retrieval and deletion."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Form, Query, UploadFile, status

from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.database import models
from app.database.repositories import ImageRepository
from app.database.schemas import (
    ImagePairUploadResponse,
    ImageRead,
    ImageUploadResponse,
    ValidationInfo,
)
from app.dependencies import CurrentUser, DbSession
from app.geospatial.image_validator import ValidationReport
from app.services import storage_service, upload_service

logger = get_logger(__name__)

router = APIRouter(prefix="/images", tags=["images"])


def _validation_info(report: ValidationReport) -> ValidationInfo:
    return ValidationInfo(
        valid=report.valid,
        format=report.format,
        modality=report.modality,  # type: ignore[arg-type]
        dimensions={"width": report.width, "height": report.height},
        bands=report.bands,
        crs=report.crs,
        resolution=report.resolution,
        geospatial_metadata_available=report.geospatial_metadata_available,
        warnings=report.warnings,
        errors=report.errors,
    )


@router.post("/upload", response_model=ImageUploadResponse,
             status_code=status.HTTP_201_CREATED, summary="Upload a single satellite image")
async def upload_image(
    db: DbSession,
    user: CurrentUser,
    file: UploadFile = File(..., description="GeoTIFF/TIFF (PNG/JPEG only in benchmark mode)"),
    benchmark_mode: bool = Form(False, description="Allow PNG/JPEG benchmark imagery"),
    modality: str | None = Form(None, description="Explicit modality override (OPTICAL/MULTISPECTRAL/SAR)"),
) -> ImageUploadResponse:
    content = await file.read()
    if not content:
        raise ValidationError("Uploaded file is empty.")

    image, report = upload_service.store_and_validate(
        db,
        filename=file.filename or "upload.tif",
        content=content,
        user_id=user.id if user else None,
        benchmark_mode=benchmark_mode,
        explicit_modality=modality,
    )
    db.commit()
    db.refresh(image)
    return ImageUploadResponse(image=ImageRead.model_validate(image),
                               validation=_validation_info(report))


@router.post("/upload-pair", response_model=ImagePairUploadResponse,
             status_code=status.HTTP_201_CREATED,
             summary="Upload two related images (bi-temporal or optical/SAR)")
async def upload_pair(
    db: DbSession,
    user: CurrentUser,
    file_a: UploadFile = File(...),
    file_b: UploadFile = File(...),
    benchmark_mode: bool = Form(False),
) -> ImagePairUploadResponse:
    content_a = await file_a.read()
    content_b = await file_b.read()
    if not content_a or not content_b:
        raise ValidationError("Both files are required and must be non-empty.")

    image_a, _ = upload_service.store_and_validate(
        db, filename=file_a.filename or "a.tif", content=content_a,
        user_id=user.id if user else None, benchmark_mode=benchmark_mode,
    )
    image_b, _ = upload_service.store_and_validate(
        db, filename=file_b.filename or "b.tif", content=content_b,
        user_id=user.id if user else None, benchmark_mode=benchmark_mode,
    )
    compatibility = upload_service.check_pair_compatibility(db, image_a, image_b)
    db.commit()
    db.refresh(image_a)
    db.refresh(image_b)
    return ImagePairUploadResponse(
        images=[ImageRead.model_validate(image_a), ImageRead.model_validate(image_b)],
        pair_compatibility=compatibility,
    )


@router.get("", response_model=list[ImageRead], summary="List uploaded images")
def list_images(
    db: DbSession,
    modality: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[ImageRead]:
    rows = ImageRepository(db).list(limit=limit, offset=offset, modality=modality)
    return [ImageRead.model_validate(r) for r in rows]


@router.get("/{image_id}", response_model=ImageRead, summary="Get image metadata")
def get_image(image_id: str, db: DbSession) -> ImageRead:
    image = ImageRepository(db).get(image_id)
    if image is None:
        image = ImageRepository(db).get_by_filename(image_id)
    if image is None:
        raise NotFoundError(f"Image '{image_id}' not found.")
    return ImageRead.model_validate(image)


@router.delete("/{image_id}", status_code=status.HTTP_200_OK,
               summary="Delete an uploaded image and its artefacts")
def delete_image(image_id: str, db: DbSession, user: CurrentUser) -> dict:
    repo = ImageRepository(db)
    image = repo.get(image_id) or repo.get_by_filename(image_id)
    if image is None:
        raise NotFoundError(f"Image '{image_id}' not found.")

    stored = image.storage_path
    repo.delete(image)
    db.commit()

    removed = storage_service.delete_artifact(stored)
    return {"deleted": True, "image_id": image_id, "file_removed": removed}
