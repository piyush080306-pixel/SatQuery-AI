"""Upload service: persist, validate and register uploaded imagery."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import ValidationError
from app.core.logging import get_logger
from app.database import models
from app.geospatial.image_validator import ValidationReport, validate_upload
from app.geospatial.image_alignment import align_pair
from app.geospatial.raster_loader import open_raster
from app.services import storage_service

logger = get_logger(__name__)


def _parse_acquisition_date(value: Any) -> dt.date | None:
    if not value:
        return None
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def store_and_validate(
    db: Session,
    *,
    filename: str,
    content: bytes,
    user_id: str | None = None,
    benchmark_mode: bool = False,
    explicit_modality: str | None = None,
) -> tuple[models.SatelliteImage, ValidationReport]:
    """Write bytes to secure storage, validate, and create the DB row."""
    if not content:
        raise ValidationError("Uploaded file is empty.")

    from app.config import settings

    if len(content) > settings.max_upload_bytes:
        raise ValidationError(
            f"File is {len(content) / 1e6:.1f} MB, exceeding the "
            f"{settings.max_upload_size_label} limit."
        )

    target = storage_service.upload_path(filename)
    target.write_bytes(content)

    report = validate_upload(
        target, benchmark_mode=benchmark_mode,
        explicit_modality=explicit_modality, declared_size=len(content),
    )

    meta = dict(report.metadata or {})
    meta["validation"] = report.to_dict()

    image = models.SatelliteImage(
        user_id=user_id,
        filename=report.metadata.get("original_filename", storage_service.sanitise_filename(filename)),
        storage_path=str(target),
        format=report.format,
        modality=report.modality,
        width=report.width,
        height=report.height,
        band_count=report.bands,
        crs=report.crs,
        resolution=report.resolution,
        acquisition_date=_parse_acquisition_date(report.metadata.get("acquisition_date")),
        bounding_geometry=_bounds_wkt(report.metadata.get("bounds"), report.crs),
        metadata_json=meta,
        checksum=report.checksum,
        size_bytes=report.size_bytes,
    )
    db.add(image)
    db.flush()
    logger.info("image_stored", image_id=image.id, filename=image.filename,
                modality=image.modality, valid=report.valid)
    return image, report


def _bounds_wkt(bounds: dict[str, float] | None, crs: str | None) -> str | None:
    if not bounds:
        return None
    left, bottom = bounds.get("left"), bounds.get("bottom")
    right, top = bounds.get("right"), bounds.get("top")
    if None in (left, bottom, right, top):
        return None
    return (
        f"POLYGON(({left} {bottom}, {right} {bottom}, {right} {top}, "
        f"{left} {top}, {left} {bottom}))"
    )


def check_pair_compatibility(db: Session, image_a: models.SatelliteImage,
                             image_b: models.SatelliteImage) -> dict[str, Any]:
    """Geometric compatibility check between two stored images."""
    result: dict[str, Any] = {
        "image_a": image_a.id, "image_b": image_b.id,
        "modalities": [image_a.modality, image_b.modality],
        "compatible": False, "steps": [], "warnings": [], "errors": [],
    }

    if not image_a.storage_path or not image_b.storage_path:
        result["errors"].append("One or both images have no stored file.")
        return result

    if image_a.modality == "UNKNOWN" or image_b.modality == "UNKNOWN":
        result["warnings"].append(
            "At least one image has UNKNOWN modality; compatibility is provisional."
        )

    try:
        raster_a = open_raster(image_a.storage_path)
        raster_b = open_raster(image_b.storage_path)
        alignment = align_pair(raster_a, raster_b)
        result.update({
            "compatible": alignment.compatible,
            "common_crs": alignment.common_crs,
            "overlap_fraction": alignment.overlap_fraction,
            "steps": alignment.steps,
            "geographic_bounds": alignment.geographic_bounds,
        })
        result["warnings"].extend(alignment.warnings)
        result["errors"].extend(alignment.errors)
    except Exception as exc:
        result["errors"].append(str(exc))

    # Temporal check for bi-temporal pairs.
    if image_a.acquisition_date and image_b.acquisition_date:
        delta_days = abs((image_a.acquisition_date - image_b.acquisition_date).days)
        result["acquisition_gap_days"] = delta_days
        if delta_days == 0:
            result["warnings"].append("Both images share the same acquisition date.")
    else:
        result["warnings"].append("Acquisition dates missing for one or both images.")

    return result
