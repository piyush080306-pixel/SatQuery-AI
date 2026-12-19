"""Input validation for uploaded imagery.

Checks extension, magic bytes, file size, raster integrity, dimensions and
metadata availability. Produces a structured :class:`ValidationReport` that
maps directly onto the API ``ValidationInfo`` schema.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.config import settings
from app.core.exceptions import CorruptImageError, ImageTooLargeError, UnsupportedFormatError
from app.core.logging import get_logger
from app.geospatial.metadata_extractor import extract_metadata
from app.geospatial.modality_detector import detect_modality

logger = get_logger(__name__)

# Raster formats always accepted.
RASTER_EXTENSIONS = {".tif", ".tiff", ".geotiff", ".gtiff"}
# Raster formats accepted for benchmark workflows only.
BENCHMARK_EXTENSIONS = {".png", ".jpg", ".jpeg"}
ALL_EXTENSIONS = RASTER_EXTENSIONS | BENCHMARK_EXTENSIONS

_MAGIC = {
    b"II*\x00": "TIFF",
    b"MM\x00*": "TIFF",
    b"\x89PNG\r\n\x1a\n": "PNG",
    b"\xff\xd8\xff": "JPEG",
}


@dataclass
class ValidationReport:
    valid: bool
    format: str
    modality: str
    width: int | None = None
    height: int | None = None
    bands: int | None = None
    crs: str | None = None
    resolution: float | None = None
    geospatial_metadata_available: bool = False
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    checksum: str | None = None
    size_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "format": self.format,
            "modality": self.modality,
            "dimensions": {"width": self.width, "height": self.height},
            "bands": self.bands,
            "crs": self.crs,
            "resolution": self.resolution,
            "geospatial_metadata_available": self.geospatial_metadata_available,
            "warnings": self.warnings,
            "errors": self.errors,
        }


def detect_format(path: Path) -> str:
    """Detect the container format from magic bytes (never from extension)."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(16)
    except OSError as exc:
        raise CorruptImageError(f"Cannot open file: {exc}") from exc
    for magic, name in _MAGIC.items():
        if head.startswith(magic):
            return name
    return "UNKNOWN"


def checksum(path: Path, *, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def validate_upload(
    path: str | Path,
    *,
    benchmark_mode: bool = False,
    explicit_modality: str | None = None,
    declared_size: int | None = None,
) -> ValidationReport:
    """Fully validate a stored upload and return a structured report."""
    path = Path(path)
    warnings: list[str] = []
    errors: list[str] = []

    if not path.exists():
        raise CorruptImageError("Uploaded file was not found on disk.")

    size = declared_size if declared_size is not None else path.stat().st_size
    if size > settings.max_upload_bytes:
        raise ImageTooLargeError(
            f"File is {size / 1e6:.1f} MB which exceeds the "
            f"{settings.max_upload_size_label} limit."
        )
    if size == 0:
        raise CorruptImageError("Uploaded file is empty.")

    ext = path.suffix.lower()
    if ext not in ALL_EXTENSIONS:
        raise UnsupportedFormatError(
            f"Unsupported file extension '{ext}'. Allowed: {sorted(ALL_EXTENSIONS)}."
        )
    if ext in BENCHMARK_EXTENSIONS and not benchmark_mode:
        raise UnsupportedFormatError(
            f"'{ext}' inputs are only accepted in benchmark workflows. "
            "Upload GeoTIFF/TIFF for analysis."
        )

    fmt = detect_format(path)
    if fmt == "UNKNOWN":
        raise CorruptImageError("File header is not a recognised TIFF/PNG/JPEG container.")
    if fmt in {"TIFF", "PNG", "JPEG"} and ext in RASTER_EXTENSIONS and fmt != "TIFF":
        warnings.append(f"Extension '{ext}' but container is {fmt}.")

    digest = checksum(path)

    if fmt in {"PNG", "JPEG"}:
        # Benchmark imagery: no geospatial metadata expected.
        from PIL import Image

        try:
            with Image.open(path) as im:
                width, height = im.size
                bands = len(im.getbands())
        except Exception as exc:
            raise CorruptImageError(f"Corrupt image: {exc}") from exc
        mod = detect_modality(explicit_modality=explicit_modality, metadata={"band_count": bands})
        return ValidationReport(
            valid=len(errors) == 0, format=fmt, modality=mod.modality,
            width=width, height=height, bands=bands,
            geospatial_metadata_available=False,
            warnings=warnings + ["Benchmark imagery: no CRS/georeferencing available."],
            errors=errors, metadata={"format": fmt}, checksum=digest, size_bytes=size,
        )

    # GeoTIFF / TIFF path.
    meta = extract_metadata(path)
    width = meta.get("width")
    height = meta.get("height")
    bands = meta.get("band_count")
    crs = meta.get("crs")

    if width is None or height is None:
        raise CorruptImageError("Raster has no readable dimensions.")
    if max(width, height) > settings.MAX_IMAGE_DIMENSION:
        warnings.append(
            f"Image dimension {width}x{height} exceeds MAX_IMAGE_DIMENSION "
            f"({settings.MAX_IMAGE_DIMENSION}); tiling will be used."
        )
    if not crs:
        warnings.append("Raster has no CRS; geospatial operations will be limited.")

    mod = detect_modality(metadata=meta, explicit_modality=explicit_modality)
    if mod.needs_confirmation:
        warnings.append(
            "Modality could not be determined with confidence; please confirm "
            "(detected: UNKNOWN)."
        )

    return ValidationReport(
        valid=len(errors) == 0,
        format="GEOTIFF" if fmt == "TIFF" else fmt,
        modality=mod.modality,
        width=width,
        height=height,
        bands=bands,
        crs=crs,
        resolution=meta.get("resolution"),
        geospatial_metadata_available=bool(meta.get("geospatial_metadata_available")),
        warnings=warnings + mod.evidence,
        errors=errors,
        metadata=meta,
        checksum=digest,
        size_bytes=size,
    )
