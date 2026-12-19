"""Pairwise image alignment.

Establishes a common geometric frame for two rasters so that change detection
and optical-SAR fusion operate on co-registered pixels. The pipeline is:

    CRS check -> reproject to common CRS -> resolution check -> resample
    -> spatial intersection -> crop to common extent -> valid-overlap check

Crucially, differing pixel dimensions are **not** treated as proof of
misalignment: only the *geographic* extents decide overlap.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from app.core.exceptions import IncompatibleImagesError
from app.core.logging import get_logger
from app.geospatial.raster_loader import RasterData
from app.geospatial.reprojection import (
    bounds_dict,
    crs_equivalent,
    raster_bounds,
    reproject_to,
)
from app.geospatial.resampling import resample_to_shape

logger = get_logger(__name__)


@dataclass
class AlignmentResult:
    raster_a: RasterData
    raster_b: RasterData
    compatible: bool
    common_crs: str | None
    overlap_fraction: float
    steps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    geographic_bounds: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "compatible": self.compatible,
            "common_crs": self.common_crs,
            "overlap_fraction": round(self.overlap_fraction, 4),
            "steps": self.steps,
            "warnings": self.warnings,
            "errors": self.errors,
            "geographic_bounds": self.geographic_bounds,
        }


def _crop_to_bounds(raster: RasterData, left: float, bottom: float,
                    right: float, top: float) -> tuple[RasterData, float]:
    """Crop a raster to geographic bounds; returns (cropped, fraction_kept)."""
    if raster.transform is None:
        return raster, 1.0
    a, b, c, d, e, f = raster.transform
    if a == 0 or e == 0:
        return raster, 1.0
    col_off = int(max(0, round((left - c) / a)))
    col_end = int(min(raster.width, round((right - c) / a)))
    row_off = int(max(0, round((top - f) / e)))
    row_end = int(min(raster.height, round((bottom - f) / e)))
    if col_end <= col_off or row_end <= row_off:
        raise IncompatibleImagesError("Images have no overlapping geographic extent.")
    arr = raster.array[:, row_off:row_end, col_off:col_end] if raster.array.ndim == 3 \
        else raster.array[row_off:row_end, col_off:col_end][None, :, :]
    new_transform = (a, b, c + a * col_off, d, e, f + e * row_off)
    fraction = (col_end - col_off) * (row_end - row_off) / (raster.width * raster.height)
    return (
        RasterData(
            array=arr, transform=new_transform, crs=raster.crs, nodata=raster.nodata,
            band_descriptions=raster.band_descriptions, dtype=raster.dtype,
            tags=raster.tags, path=raster.path,
        ),
        fraction,
    )


def align_pair(raster_a: RasterData, raster_b: RasterData,
               *, target_crs: str | None = None,
               max_resolution_ratio: float = 4.0) -> AlignmentResult:
    """Align two rasters into a common frame suitable for pair analysis."""
    steps: list[str] = []
    warnings: list[str] = []
    errors: list[str] = []

    # 1. CRS check.
    if raster_a.crs and raster_b.crs and not crs_equivalent(raster_a.crs, raster_b.crs):
        common = target_crs or raster_a.crs
        warnings.append(f"CRS mismatch ({raster_a.crs} vs {raster_b.crs}); reprojecting to {common}.")
        raster_b = reproject_to(raster_b, common).raster
        if not crs_equivalent(raster_a.crs, common):
            raster_a = reproject_to(raster_a, common).raster
        steps.append(f"reproject -> {common}")
    common_crs = raster_a.crs or raster_b.crs
    steps.append("crs_check")

    # 2. Resolution check.
    res_a = abs(raster_a.transform[0]) if raster_a.transform else None
    res_b = abs(raster_b.transform[0]) if raster_b.transform else None
    if res_a and res_b:
        ratio = max(res_a, res_b) / min(res_a, res_b)
        if ratio > max_resolution_ratio:
            errors.append(
                f"Resolution ratio {ratio:.2f}x exceeds the {max_resolution_ratio}x limit; "
                "co-registration would be unreliable."
            )
        elif ratio > 1.01:
            target = max(res_a, res_b)
            out_h = max(1, int(round(raster_b.height * res_b / target)))
            out_w = max(1, int(round(raster_b.width * res_b / target)))
            raster_b = resample_to_shape(raster_b, out_h, out_w, "bilinear").raster
            warnings.append(f"Resampled B to {target:.2f}m to match A.")
            steps.append("resample")
    else:
        warnings.append("One or both rasters lack a resolution; skipped resolution check.")

    # 3. Spatial intersection.
    overlap_fraction = 1.0
    geo_bounds = None
    if raster_a.crs and raster_b.crs and raster_a.transform and raster_b.transform:
        la, ba, ra, ta = raster_bounds(raster_a)
        lb, bb, rb, tb = raster_bounds(raster_b)
        il, ib, ir, it = max(la, lb), max(ba, bb), min(ra, rb), min(ta, tb)
        if ir <= il or it <= ib:
            raise IncompatibleImagesError(
                "Images do not overlap geographically; cannot co-register."
            )
        area_overlap = (ir - il) * (it - ib)
        area_a = (ra - la) * (ta - ba)
        area_b = (rb - lb) * (tb - bb)
        overlap_fraction = area_overlap / max(area_a, area_b)
        raster_a, frac_a = _crop_to_bounds(raster_a, il, ib, ir, it)
        raster_b, frac_b = _crop_to_bounds(raster_b, il, ib, ir, it)
        overlap_fraction = min(overlap_fraction, frac_a, frac_b)
        geo_bounds = {"left": il, "bottom": ib, "right": ir, "top": it}
        steps.append("crop_to_overlap")
        if overlap_fraction < 0.05:
            warnings.append(
                f"Only {overlap_fraction * 100:.1f}% geographic overlap between the two images."
            )
    else:
        warnings.append(
            "Missing CRS or georeferencing; falling back to dimension-based pairing."
        )
        if (raster_a.height, raster_a.width) != (raster_b.height, raster_b.width):
            raster_b = resample_to_shape(raster_b, raster_a.height, raster_a.width, "bilinear").raster
            warnings.append("Resampled B to A's pixel dimensions (no georeferencing available).")
        steps.append("dimension_align")
        overlap_fraction = 1.0

    # 4. Valid-pixel overlap check.
    valid_overlap = 0.0
    try:
        va = raster_a.valid_mask()
        vb = raster_b.valid_mask()
        if va.shape == vb.shape and va.size:
            valid_overlap = float(np.logical_and(va, vb).mean())
            if valid_overlap < 0.05:
                warnings.append(f"Only {valid_overlap * 100:.1f}% valid-pixel overlap.")
        steps.append("valid_overlap_check")
    except Exception:
        pass

    compatible = len(errors) == 0 and overlap_fraction > 0.0
    return AlignmentResult(
        raster_a=raster_a, raster_b=raster_b, compatible=compatible,
        common_crs=common_crs, overlap_fraction=overlap_fraction,
        steps=steps, warnings=warnings, errors=errors, geographic_bounds=geo_bounds,
    )
