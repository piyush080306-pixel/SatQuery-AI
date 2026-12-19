"""CRS reprojection utilities (rasterio.warp based)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from app.core.exceptions import IncompatibleImagesError
from app.core.logging import get_logger
from app.geospatial.raster_loader import RasterData, require_rasterio

logger = get_logger(__name__)

try:  # pragma: no cover
    import rasterio
    from rasterio.warp import calculate_default_transform, reproject as rio_reproject
    from rasterio.enums import Resampling
    from rasterio.crs import CRS
    _HAVE = True
except Exception:  # pragma: no cover
    _HAVE = False


@dataclass
class ReprojectionResult:
    raster: RasterData
    source_crs: str | None
    target_crs: str
    reprojected: bool
    warnings: list[str]


def is_valid_crs(crs: str | None) -> bool:
    if not crs or not _HAVE:
        return False
    try:
        CRS.from_user_input(crs)
        return True
    except Exception:
        return False


def crs_equivalent(a: str | None, b: str | None) -> bool:
    if not a or not b or not _HAVE:
        return a == b
    try:
        return CRS.from_user_input(a).equals(CRS.from_user_input(b))
    except Exception:
        return a == b


def raster_bounds(raster: RasterData) -> tuple[float, float, float, float]:
    """Return (left, bottom, right, top) from the affine transform."""
    if raster.transform is None:
        raise IncompatibleImagesError("Raster has no affine transform; cannot compute bounds.")
    a, b, c, d, e, f = raster.transform
    left = c
    top = f
    right = c + a * raster.width
    bottom = f + e * raster.height
    return left, min(bottom, top), right, max(bottom, top)


def bounds_dict(raster: RasterData) -> dict[str, Any] | None:
    try:
        left, bottom, right, top = raster_bounds(raster)
        return {"left": left, "bottom": bottom, "right": right, "top": top}
    except Exception:
        return None


def reproject_to(raster: RasterData, target_crs: str,
                 resampling: str = "bilinear") -> ReprojectionResult:
    """Reproject ``raster`` to ``target_crs``.

    Falls back to the source raster (with a warning) when the raster has no
    CRS/transform, because reprojection is then mathematically undefined.
    """
    require_rasterio()
    warnings: list[str] = []

    if not raster.crs or raster.transform is None:
        warnings.append("Source raster has no CRS/transform; reprojection skipped.")
        return ReprojectionResult(raster, raster.crs, target_crs, False, warnings)

    if crs_equivalent(raster.crs, target_crs):
        return ReprojectionResult(raster, raster.crs, target_crs, False, warnings)

    resample_enum = getattr(Resampling, resampling, Resampling.bilinear)
    src_crs = CRS.from_user_input(raster.crs)
    dst_crs = CRS.from_user_input(target_crs)

    transform, width, height = calculate_default_transform(
        src_crs, dst_crs, raster.width, raster.height, *raster_bounds(raster)
    )
    out = np.zeros((raster.bands, height, width), dtype=np.float32)
    for band in range(raster.bands):
        rio_reproject(
            source=raster.array[band],
            destination=out[band],
            src_transform=raster.transform,
            src_crs=src_crs,
            dst_transform=transform,
            dst_crs=dst_crs,
            resampling=resample_enum,
            src_nodata=raster.nodata,
            dst_nodata=raster.nodata,
        )
    warnings.append(f"Reprojected {raster.crs} -> {target_crs} ({resampling}).")
    return ReprojectionResult(
        raster=RasterData(
            array=out,
            transform=tuple(transform)[:6],
            crs=target_crs,
            nodata=raster.nodata,
            band_descriptions=raster.band_descriptions,
            dtype="float32",
            tags=raster.tags,
            path=raster.path,
        ),
        source_crs=raster.crs,
        target_crs=target_crs,
        reprojected=True,
        warnings=warnings,
    )
