"""Raster I/O built on rasterio.

Provides a thin, typed wrapper (:class:`RasterData`) around a raster dataset
plus windowed reads for large rasters. Import of ``rasterio`` is deferred so
that the rest of the backend can start even when geospatial libraries are not
installed; any attempt to actually read a raster then raises a clear error.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from app.core.exceptions import CorruptImageError, UnsupportedFormatError
from app.core.logging import get_logger

logger = get_logger(__name__)

RASTERIO_IMPORT_ERROR: str | None = None
try:  # pragma: no cover - exercised implicitly
    import rasterio
    from rasterio.windows import Window
    from rasterio.enums import Resampling as RasterioResampling

    _HAVE_RASTERIO = True
except Exception as exc:  # pragma: no cover
    rasterio = None  # type: ignore
    Window = None  # type: ignore
    RasterioResampling = None  # type: ignore
    _HAVE_RASTERIO = False
    RASTERIO_IMPORT_ERROR = str(exc)


def require_rasterio() -> None:
    if not _HAVE_RASTERIO:
        raise UnsupportedFormatError(
            "Geospatial support is unavailable: the 'rasterio' package is not "
            f"installed or failed to import ({RASTERIO_IMPORT_ERROR})."
        )


@dataclass
class RasterData:
    """In-memory raster: array shaped (bands, height, width) plus metadata."""

    array: np.ndarray
    transform: tuple[float, ...] | None = None
    crs: str | None = None
    nodata: float | None = None
    band_descriptions: list[str] = field(default_factory=list)
    dtype: str | None = None
    tags: dict[str, Any] = field(default_factory=dict)
    path: str | None = None

    @property
    def bands(self) -> int:
        return int(self.array.shape[0]) if self.array.ndim == 3 else 1

    @property
    def height(self) -> int:
        return int(self.array.shape[-2])

    @property
    def width(self) -> int:
        return int(self.array.shape[-1])

    def valid_mask(self) -> np.ndarray:
        """Boolean mask of valid (non-nodata, finite) pixels, shape (H, W)."""
        arr = self.array
        if arr.ndim == 3:
            finite = np.isfinite(arr)
            if self.nodata is not None:
                finite &= ~np.isclose(arr, self.nodata)
            return finite.all(axis=0)
        finite = np.isfinite(arr)
        if self.nodata is not None:
            finite &= ~np.isclose(arr, self.nodata)
        return finite


def open_raster(path: str | Path) -> RasterData:
    """Read an entire raster into memory."""
    require_rasterio()
    path = Path(path)
    if not path.exists():
        raise CorruptImageError(f"Raster file does not exist: {path.name}")
    try:
        with rasterio.open(path) as ds:
            array = ds.read()
            return RasterData(
                array=array,
                transform=tuple(ds.transform)[:6] if ds.transform else None,
                crs=ds.crs.to_string() if ds.crs else None,
                nodata=ds.nodata,
                band_descriptions=list(ds.descriptions) if ds.descriptions else [],
                dtype=str(ds.dtypes[0]) if ds.dtypes else None,
                tags={**ds.tags(), **({"band_tags": [ds.tags(i) for i in ds.indexes]})},
                path=str(path),
            )
    except rasterio.errors.RasterioIOError as exc:  # type: ignore[attr-defined]
        raise CorruptImageError(f"Could not read raster '{path.name}': {exc}") from exc
    except Exception as exc:
        raise CorruptImageError(f"Corrupt or unreadable raster '{path.name}': {exc}") from exc


def read_window(path: str | Path, row_off: int, col_off: int, height: int, width: int) -> RasterData:
    """Read a single window (tile) from a raster without loading the whole file."""
    require_rasterio()
    with rasterio.open(path) as ds:  # type: ignore[union-attr]
        window = Window(col_off=col_off, row_off=row_off, width=width, height=height)
        array = ds.read(window=window)
        return RasterData(
            array=array,
            transform=tuple(ds.window_transform(window))[:6],
            crs=ds.crs.to_string() if ds.crs else None,
            nodata=ds.nodata,
            band_descriptions=list(ds.descriptions) if ds.descriptions else [],
            dtype=str(ds.dtypes[0]) if ds.dtypes else None,
            path=str(path),
        )


def iter_tiles(path: str | Path, tile_size: int = 512):
    """Yield (row_off, col_off, RasterData) tiles covering the raster."""
    require_rasterio()
    with rasterio.open(path) as ds:  # type: ignore[union-attr]
        h, w = ds.height, ds.width
        for row_off in range(0, h, tile_size):
            for col_off in range(0, w, tile_size):
                th = min(tile_size, h - row_off)
                tw = min(tile_size, w - col_off)
                yield row_off, col_off, read_window(path, row_off, col_off, th, tw)


def write_raster(path: str | Path, data: RasterData) -> str:
    """Persist a :class:`RasterData` back to disk as a GeoTIFF."""
    require_rasterio()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    count, height, width = (
        data.array.shape if data.array.ndim == 3 else (1, *data.array.shape)
    )
    profile = {
        "driver": "GTiff",
        "count": count,
        "height": height,
        "width": width,
        "dtype": data.array.dtype.name,
        "crs": data.crs,
        "transform": rasterio.transform.Affine(*data.transform) if data.transform else None,  # type: ignore[union-attr]
        "nodata": data.nodata,
        "compress": "lzw",
    }
    with rasterio.open(path, "w", **profile) as ds:  # type: ignore[union-attr]
        ds.write(data.array if data.array.ndim == 3 else data.array[None, :, :])
    return str(path)
