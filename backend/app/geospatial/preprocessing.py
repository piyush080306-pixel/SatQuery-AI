"""Sensor-aware preprocessing.

Two explicit paths:

* :func:`preprocess_optical` — band selection, reflectance scaling (only when
  the metadata actually supports it), RGB composition, normalisation, NoData
  handling and optional cloud/nodata masking.
* :func:`preprocess_sar` — representation handling (linear / power / dB),
  explicit linear<->dB conversion, NoData handling, sensor-agnostic
  normalisation and optional speckle filtering.

SAR representations are never assumed to be identical. The detected/declared
representation is always reported back so downstream models know what they got.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

from app.core.logging import get_logger
from app.geospatial.raster_loader import RasterData

logger = get_logger(__name__)

try:  # pragma: no cover
    import cv2
    _HAVE_CV2 = True
except Exception:  # pragma: no cover
    _HAVE_CV2 = False

SARRepresentation = Literal["linear", "power", "dB", "unknown"]

# Reflectance scaling factors are applied ONLY when the metadata declares the
# corresponding scaling. They are not guessed.
_REFLECTANCE_SCALES = {"float": 1.0, "uint16": 1.0 / 10000.0, "uint8": 1.0 / 255.0}


@dataclass
class PreprocessResult:
    array: np.ndarray                     # (C, H, W) float32
    meta: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Optical
# --------------------------------------------------------------------------- #

def preprocess_optical(
    raster: RasterData,
    *,
    band_indices: list[int] | None = None,
    reflectance_scale: bool | None = None,
    normalize: bool = True,
    percentile_clip: tuple[float, float] = (2.0, 98.0),
    cloud_mask: bool = False,
) -> PreprocessResult:
    """Preprocess an optical/multispectral raster into a float32 (C,H,W) cube."""
    warnings: list[str] = []
    arr = raster.array
    if arr.ndim == 2:
        arr = arr[None, :, :]
    arr = arr.astype(np.float32)

    # Band selection.
    if band_indices:
        valid = [i for i in band_indices if 0 <= i < arr.shape[0]]
        if len(valid) != len(band_indices):
            warnings.append("Some requested band indices were out of range and were dropped.")
        arr = arr[valid]

    # NoData handling.
    if raster.nodata is not None:
        nodata_mask = np.isclose(arr, raster.nodata)
        arr = np.where(nodata_mask, np.nan, arr)
        warnings.append("NoData pixels marked as NaN.")

    # Reflectance scaling — only when explicitly requested or when the dtype
    # and tags support it.
    scale = 1.0
    applied = False
    if reflectance_scale is None:
        reflectance_scale = str(raster.dtype).startswith("uint") and any(
            "reflect" in str(k).lower() or "scale" in str(k).lower() for k in (raster.tags or {})
        )
    if reflectance_scale:
        scale = _REFLECTANCE_SCALES.get(str(raster.dtype), 1.0)
        applied = scale != 1.0
        arr = arr * scale
        if applied:
            warnings.append(f"Applied reflectance scale {scale:g} for dtype {raster.dtype}.")

    # Per-band percentile normalisation.
    if normalize:
        out = np.empty_like(arr, dtype=np.float32)
        for c in range(arr.shape[0]):
            band = arr[c]
            finite = band[np.isfinite(band)]
            if finite.size == 0:
                out[c] = band
                continue
            lo, hi = np.percentile(finite, percentile_clip)
            if hi - lo < 1e-12:
                out[c] = np.zeros_like(band)
            else:
                out[c] = np.clip((band - lo) / (hi - lo), 0.0, 1.0)
        arr = out

    # Optional cloud / nodata masking via a brightness heuristic. This is an
    # explicit heuristic mask (reported as such), not a trained cloud model.
    masked_fraction = 0.0
    if cloud_mask and arr.shape[0] >= 3:
        brightness = arr[:3].mean(axis=0)
        cloud = brightness > 0.92
        masked_fraction = float(cloud.mean())
        arr = np.where(cloud[None, :, :], np.nan, arr)
        warnings.append(
            f"Applied heuristic brightness cloud mask (>{0.92}); "
            f"{masked_fraction * 100:.2f}% of pixels masked. Not a trained cloud detector."
        )

    meta = {
        "bands": int(arr.shape[0]),
        "height": int(arr.shape[1]),
        "width": int(arr.shape[2]),
        "reflectance_scaling_applied": applied,
        "normalized": normalize,
        "cloud_mask_applied": bool(cloud_mask),
        "masked_fraction": masked_fraction,
        "band_descriptions": raster.band_descriptions,
    }
    return PreprocessResult(array=arr, meta=meta, warnings=warnings)


def to_rgb(raster: RasterData, red: int = 0, green: int = 1, blue: int = 2,
           *, stretch: bool = True) -> PreprocessResult:
    """Compose an 8-bit RGB image (H,W,3) for VLM input / visual evidence."""
    warnings: list[str] = []
    arr = raster.array
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr])
    if arr.shape[0] < 3:
        arr = np.repeat(arr[:1], 3, axis=0)
        warnings.append("Fewer than 3 bands; replicated the first band to form RGB.")
    idx = [red, green, blue]
    if max(idx) >= arr.shape[0]:
        idx = [0, min(1, arr.shape[0] - 1), min(2, arr.shape[0] - 1)]
        warnings.append("Requested RGB band indices out of range; used defaults.")
    rgb = arr[idx].astype(np.float32)
    if raster.nodata is not None:
        rgb = np.where(np.isclose(rgb, raster.nodata), np.nan, rgb)
    if stretch:
        for c in range(3):
            band = rgb[c]
            finite = band[np.isfinite(band)]
            if finite.size:
                lo, hi = np.percentile(finite, (2, 98))
                if hi - lo > 1e-12:
                    rgb[c] = np.clip((band - lo) / (hi - lo), 0, 1)
    rgb = np.nan_to_num(rgb, nan=0.0)
    image = (np.transpose(rgb, (1, 2, 0)) * 255).astype(np.uint8)
    return PreprocessResult(array=image, meta={"channels": 3}, warnings=warnings)


# --------------------------------------------------------------------------- #
# SAR
# --------------------------------------------------------------------------- #

def detect_sar_representation(raster: RasterData,
                              declared: str | None = None) -> SARRepresentation:
    """Determine whether SAR samples are linear, power or dB.

    Prefers the declared representation from metadata; otherwise applies a
    documented range-based heuristic and flags the result as inferred.
    """
    if declared:
        d = declared.lower()
        if d in {"db", "decibel", "log"}:
            return "dB"
        if d in {"linear", "amplitude", "sigma0", "gamma0", "beta0"}:
            return "linear"
        if d in {"power", "intensity"}:
            return "power"
    tags = raster.tags or {}
    declared_tag = str(tags.get("representation") or "").lower()
    if declared_tag in {"db", "decibel", "log"}:
        return "dB"
    arr = raster.array
    finite = arr[np.isfinite(arr)]
    if finite.size:
        if finite.min() < 0:
            return "dB"
        if finite.max() > 50 and finite.min() >= 0:
            return "power"
    return "unknown"


def db_to_linear(db: np.ndarray) -> np.ndarray:
    return np.power(10.0, db / 10.0)


def linear_to_db(linear: np.ndarray, floor: float = 1e-6) -> np.ndarray:
    return 10.0 * np.log10(np.maximum(linear, floor))


def lee_filter(band: np.ndarray, size: int = 5) -> np.ndarray:
    """Speckle reduction (Lee filter). Only applied when explicitly requested."""
    if not _HAVE_CV2:
        return band
    k = size if size % 2 == 1 else size + 1
    mean = cv2.blur(band, (k, k))
    sq_mean = cv2.blur(band * band, (k, k))
    var = np.maximum(sq_mean - mean * mean, 0.0)
    overall_var = float(np.nanvar(band))
    if overall_var < 1e-12:
        return band
    weight = var / (var + overall_var)
    filtered = mean + weight * (band - mean)
    return np.where(np.isfinite(band), filtered, band)


def preprocess_sar(
    raster: RasterData,
    *,
    representation: str | None = None,
    to_db: bool = True,
    normalize: bool = True,
    speckle_filter: bool = False,
    filter_size: int = 5,
) -> PreprocessResult:
    """Preprocess a SAR raster, returning a normalised float32 (C,H,W) cube."""
    warnings: list[str] = []
    arr = raster.array
    if arr.ndim == 2:
        arr = arr[None, :, :]
    arr = arr.astype(np.float32)

    if raster.nodata is not None:
        arr = np.where(np.isclose(arr, raster.nodata), np.nan, arr)
        warnings.append("NoData pixels marked as NaN.")

    rep = detect_sar_representation(raster, representation)
    warnings.append(f"SAR representation detected/declared as '{rep}'.")

    # Normalise all channels into a common dB domain when requested.
    if to_db:
        if rep == "linear":
            arr = linear_to_db(arr)
            warnings.append("Converted linear backscatter -> dB.")
        elif rep == "power":
            arr = linear_to_db(arr)
            warnings.append("Converted power/intensity -> dB.")
        elif rep == "dB":
            pass
        else:
            warnings.append("Representation unknown; left values untouched (no conversion applied).")

    if speckle_filter:
        arr = np.stack([lee_filter(arr[c], filter_size) for c in range(arr.shape[0])])
        warnings.append(f"Applied Lee speckle filter (size={filter_size}).")

    if normalize:
        out = np.empty_like(arr, dtype=np.float32)
        for c in range(arr.shape[0]):
            band = arr[c]
            finite = band[np.isfinite(band)]
            if finite.size == 0:
                out[c] = band
                continue
            lo, hi = np.percentile(finite, (2, 98))
            if hi - lo < 1e-12:
                out[c] = np.zeros_like(band)
            else:
                out[c] = np.clip((band - lo) / (hi - lo), 0.0, 1.0)
        arr = out

    meta = {
        "bands": int(arr.shape[0]),
        "height": int(arr.shape[1]),
        "width": int(arr.shape[2]),
        "representation": rep,
        "converted_to_db": to_db and rep in {"linear", "power"},
        "speckle_filter": speckle_filter,
        "normalized": normalize,
        "polarizations": raster.band_descriptions,
    }
    return PreprocessResult(array=arr, meta=meta, warnings=warnings)
