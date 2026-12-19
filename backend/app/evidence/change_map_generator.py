"""Change-map rendering.

Produces (a) a probability heatmap and (b) a binary change overlay on the
"before" image. Rendered maps are evidence artefacts, not ground truth.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)


def probability_heatmap(prob_map: np.ndarray) -> np.ndarray:
    """Map a [0,1] probability field to an RGB heatmap (uint8)."""
    probs = np.nan_to_num(np.asarray(prob_map, dtype=np.float32), nan=0.0)
    probs = np.clip(probs, 0.0, 1.0)
    # Simple blue->red ramp (no matplotlib dependency required).
    r = (probs * 255).astype(np.uint8)
    b = ((1 - probs) * 255).astype(np.uint8)
    g = np.zeros_like(r)
    return np.stack([r, g, b], axis=-1)


def change_overlay(image_rgb: np.ndarray, mask: np.ndarray,
                   color: tuple[int, int, int] = (255, 40, 40),
                   alpha: float = 0.5) -> np.ndarray:
    """Overlay the binary change mask on the source image."""
    base = np.asarray(image_rgb)
    if base.ndim == 2:
        base = np.stack([base] * 3, axis=-1)
    base = base.astype(np.float32)
    m = np.asarray(mask).astype(bool)
    if m.shape != base.shape[:2]:
        from app.geospatial.resampling import _resize_band

        m = _resize_band(m.astype(np.float32), base.shape[0], base.shape[1], "nearest") > 0.5
    canvas = base.copy()
    canvas[m] = (1 - alpha) * base[m] + alpha * np.array(color, dtype=np.float32)
    return np.clip(canvas, 0, 255).astype(np.uint8)


def save_change_artifacts(prob_map: np.ndarray, mask: np.ndarray, image_rgb: np.ndarray,
                          results_dir: str | Path, stem: str) -> dict[str, str]:
    """Write heatmap + overlay PNGs and return their paths."""
    from PIL import Image

    results_dir = Path(results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    heat_path = results_dir / f"{stem}_change_heatmap.png"
    overlay_path = results_dir / f"{stem}_change_overlay.png"
    Image.fromarray(probability_heatmap(prob_map)).save(heat_path)
    Image.fromarray(change_overlay(image_rgb, mask)).save(overlay_path)
    return {"change_heatmap": str(heat_path), "change_overlay": str(overlay_path)}
