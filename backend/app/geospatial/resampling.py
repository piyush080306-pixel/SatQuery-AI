"""Resolution / size resampling utilities."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.core.logging import get_logger
from app.geospatial.raster_loader import RasterData

logger = get_logger(__name__)

try:  # pragma: no cover
    import cv2
    _HAVE_CV2 = True
except Exception:  # pragma: no cover
    _HAVE_CV2 = False


@dataclass
class ResampleResult:
    raster: RasterData
    original_shape: tuple[int, int]
    new_shape: tuple[int, int]
    method: str


def _resize_band(band: np.ndarray, out_h: int, out_w: int, method: str) -> np.ndarray:
    if band.shape == (out_h, out_w):
        return band.astype(np.float32)
    if _HAVE_CV2:
        interp = {
            "nearest": cv2.INTER_NEAREST,
            "bilinear": cv2.INTER_LINEAR,
            "cubic": cv2.INTER_CUBIC,
            "area": cv2.INTER_AREA,
        }.get(method, cv2.INTER_LINEAR)
        return cv2.resize(band.astype(np.float32), (out_w, out_h), interpolation=interp)
    # Pure-numpy nearest-neighbour fallback.
    rows = (np.linspace(0, band.shape[0] - 1, out_h)).astype(int)
    cols = (np.linspace(0, band.shape[1] - 1, out_w)).astype(int)
    return band[np.ix_(rows, cols)].astype(np.float32)


def resample_to_shape(raster: RasterData, out_h: int, out_w: int,
                      method: str = "bilinear") -> ResampleResult:
    """Resample every band to (out_h, out_w)."""
    bands = raster.array if raster.array.ndim == 3 else raster.array[None, :, :]
    out = np.stack([_resize_band(bands[i], out_h, out_w, method) for i in range(bands.shape[0])])

    # Scale the affine transform so georeferencing stays consistent.
    transform = None
    if raster.transform is not None:
        a, b, c, d, e, f = raster.transform
        sx = raster.width / out_w
        sy = raster.height / out_h
        transform = (a * sx, b, c, d, e * sy, f)

    return ResampleResult(
        raster=RasterData(
            array=out, transform=transform, crs=raster.crs, nodata=raster.nodata,
            band_descriptions=raster.band_descriptions, dtype="float32",
            tags=raster.tags, path=raster.path,
        ),
        original_shape=(raster.height, raster.width),
        new_shape=(out_h, out_w),
        method=method,
    )


def resample_to_resolution(raster: RasterData, target_resolution: float,
                           method: str = "bilinear") -> ResampleResult:
    """Resample so that the ground sample distance matches ``target_resolution``."""
    if raster.transform is None:
        raise ValueError("Cannot resample by resolution without an affine transform.")
    native = abs(raster.transform[0])
    if native <= 0:
        raise ValueError("Invalid pixel size in transform.")
    scale = native / target_resolution
    out_h = max(1, int(round(raster.height * scale)))
    out_w = max(1, int(round(raster.width * scale)))
    result = resample_to_shape(raster, out_h, out_w, method)
    result.method = f"{method}@{target_resolution}m"
    return result
