"""Read-only artefact and raster-preview endpoints for the frontend.

The analysis APIs reference visual evidence by server-side path
(``evidence[].artifact_path`` — change heatmaps, overlays, annotated detection
boxes). Browsers cannot load a local filesystem path, so this module exposes
those bytes through a strictly read-only, storage-confined endpoint, and adds a
rendered PNG preview for an uploaded raster so the geospatial canvas can display
the *real* pixels of the uploaded scene.

Both endpoints are additive: they change no existing behaviour and expose
nothing that is not already returned to the client.
"""
from __future__ import annotations

import io
from pathlib import Path

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse, Response

from app.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.database import models
from app.dependencies import DbSession
from app.geospatial.preprocessing import to_rgb
from app.geospatial.raster_loader import open_raster

logger = get_logger(__name__)

router = APIRouter(tags=["artifacts"])

_PLAIN_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}

_MEDIA_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".pdf": "application/pdf",
    ".json": "application/json",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}


def _allowed_roots() -> list[Path]:
    return [
        Path(p).resolve()
        for p in (
            settings.UPLOAD_DIR,
            settings.PROCESSED_DIR,
            settings.RESULTS_DIR,
            settings.REPORTS_DIR,
        )
    ]


def _resolve_within_storage(raw: str) -> Path:
    candidate = Path(raw).resolve()
    for root in _allowed_roots():
        if candidate == root or root in candidate.parents:
            return candidate
    raise ValidationError("Requested artefact is outside the storage root.")


def _media_type(path: Path) -> str:
    return _MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")


def _find_image(db: DbSession, image_id: str) -> models.SatelliteImage:
    image = db.get(models.SatelliteImage, image_id)
    if image is None:
        image = (
            db.query(models.SatelliteImage)
            .filter(models.SatelliteImage.filename == image_id)
            .first()
        )
    if image is None:
        raise NotFoundError(f"Image '{image_id}' not found.")
    if not image.storage_path or not Path(image.storage_path).exists():
        raise NotFoundError(f"Image '{image_id}' has no stored file on disk.")
    return image


def _render_preview(path: Path, max_size: int) -> bytes:
    """Return PNG bytes for a raster; fall back to raw bytes for plain images."""
    try:
        raster = open_raster(path)
        rgb = to_rgb(raster).array
    except Exception as exc:  # noqa: BLE001 - fall back for non-geospatial images
        if path.suffix.lower() in _PLAIN_IMAGE_SUFFIXES:
            return path.read_bytes()
        raise ValidationError(f"Could not render a preview for this raster: {exc}") from exc

    try:
        from PIL import Image
    except Exception as exc:  # pragma: no cover - Pillow is a core dependency
        raise ValidationError(f"Image rendering unavailable: {exc}") from exc

    image = Image.fromarray(rgb, mode="RGB")
    image.thumbnail((max_size, max_size))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


@router.get("/artifacts", summary="Download a stored analysis artefact")
def get_artifact(
    path: str = Query(..., description="Absolute path from evidence[].artifact_path"),
) -> FileResponse:
    resolved = _resolve_within_storage(path)
    if not resolved.exists() or not resolved.is_file():
        raise NotFoundError("Artefact not found on disk.")
    return FileResponse(str(resolved), media_type=_media_type(resolved))


@router.get("/images/{image_id}/preview", summary="Rendered PNG preview of an uploaded raster")
def image_preview(
    image_id: str,
    db: DbSession,
    max_size: int = Query(768, ge=64, le=2048),
) -> Response:
    image = _find_image(db, image_id)
    png = _render_preview(Path(image.storage_path), max_size)
    return Response(
        content=png,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=300"},
    )
