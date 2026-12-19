"""Metadata extraction from raster datasets.

Returns a normalised dictionary regardless of the source sensor. Values are
read directly from the file; nothing is invented. When a field is not present
in the raster it is reported as ``None``.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

try:  # pragma: no cover
    import rasterio
    _HAVE = True
except Exception:  # pragma: no cover
    _HAVE = False


_DATE_PATTERNS = [
    re.compile(r"(20\d{2})[-_:/]?(\d{2})[-_:/]?(\d{2})"),
    re.compile(r"(20\d{2})(\d{2})(\d{2})"),
]
_DATE_TAG_KEYS = (
    "acquisition_date", "date", "DATE_ACQUIRED", "ACQUISITION_DATE",
    "SENSING_TIME", "SENSING_DATE", "PRODUCT_DATE", "TIFFTAG_DATETIME",
)
_SENSOR_TAG_KEYS = (
    "sensor", "SENSOR", "SENSOR_ID", "SPACECRAFT_NAME", "PLATFORM",
    "INSTRUMENT", "MISSION", "PRODUCT_TYPE",
)


def _parse_date(text: str | None) -> str | None:
    if not text:
        return None
    for pattern in _DATE_PATTERNS:
        m = pattern.search(str(text))
        if m:
            y, mo, d = m.groups()
            try:
                if 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
                    return f"{y}-{mo}-{d}"
            except ValueError:
                continue
    return None


def extract_metadata(path: str | Path) -> dict[str, Any]:
    """Extract structured metadata from a raster file."""
    if not _HAVE:
        return {"geospatial_metadata_available": False, "error": "rasterio unavailable"}

    path = Path(path)
    meta: dict[str, Any] = {"geospatial_metadata_available": False}

    with rasterio.open(path) as ds:  # type: ignore[union-attr]
        bounds = ds.bounds
        meta.update(
            {
                "width": ds.width,
                "height": ds.height,
                "band_count": ds.count,
                "dtype": str(ds.dtypes[0]) if ds.dtypes else None,
                "dtypes": [str(d) for d in ds.dtypes],
                "crs": ds.crs.to_string() if ds.crs else None,
                "transform": list(ds.transform)[:6] if ds.transform else None,
                "bounds": {
                    "left": bounds.left,
                    "bottom": bounds.bottom,
                    "right": bounds.right,
                    "top": bounds.top,
                },
                "resolution": abs(ds.transform.a) if ds.transform else None,
                "nodata": ds.nodata,
                "band_descriptions": [d for d in (ds.descriptions or [])],
                "geospatial_metadata_available": ds.crs is not None,
                "driver": ds.driver,
            }
        )

        tags: dict[str, Any] = dict(ds.tags())
        band_tags: list[dict[str, Any]] = []
        for i in ds.indexes:
            t = ds.tags(i)
            if t:
                band_tags.append({"band": i, **t})
        if band_tags:
            tags["band_tags"] = band_tags
        meta["tags"] = tags

        # Acquisition date — from tags or filename.
        acq = None
        for key in _DATE_TAG_KEYS:
            if key in tags:
                acq = _parse_date(str(tags[key]))
                if acq:
                    break
        if not acq:
            acq = _parse_date(path.stem)
        meta["acquisition_date"] = acq

        # Sensor — from tags only; never guessed from dimensions.
        sensor = None
        for key in _SENSOR_TAG_KEYS:
            if key in tags:
                sensor = str(tags[key])
                break
        meta["sensor"] = sensor

        # Colour interpretation helps modality detection but is not conclusive.
        try:
            meta["colorinterp"] = [str(ci) for ci in ds.colorinterp]
        except Exception:
            meta["colorinterp"] = []

    return meta
