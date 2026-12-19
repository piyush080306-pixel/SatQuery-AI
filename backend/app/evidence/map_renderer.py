"""Optional geographic map rendering (matplotlib).

Renders a class/change map with a coordinate frame when geospatial metadata is
available. Degrades to a plain image when it is not.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)


def render_map(data: np.ndarray, out_path: str | Path, *, title: str = "SatQuery AI",
               bounds: dict[str, float] | None = None, crs: str | None = None,
               cmap: str = "viridis", colorbar_label: str = "") -> str | None:
    """Render ``data`` (2-D) to a PNG. Returns the path or None if matplotlib is absent."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:  # pragma: no cover
        logger.warning("map_render_skipped", error=str(exc))
        return None

    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(7, 6), dpi=110)
    extent = None
    if bounds:
        extent = [bounds["left"], bounds["right"], bounds["bottom"], bounds["top"]]
    image = ax.imshow(np.asarray(data), cmap=cmap, extent=extent)
    ax.set_title(title, fontsize=11)
    if extent:
        ax.set_xlabel(f"Easting ({crs or 'native'})", fontsize=9)
        ax.set_ylabel(f"Northing ({crs or 'native'})", fontsize=9)
    else:
        ax.set_xlabel("pixel column", fontsize=9)
        ax.set_ylabel("pixel row", fontsize=9)
    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    if colorbar_label:
        cbar.set_label(colorbar_label, fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return str(path)
