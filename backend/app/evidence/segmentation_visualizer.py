"""Segmentation / class-map visualisation."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)

CLASS_COLORS = np.array([
    [0, 0, 0],        # background
    [30, 100, 220],   # water
    [220, 60, 60],    # built-up
    [40, 170, 60],    # vegetation
    [190, 160, 110],  # bare soil
    [230, 200, 60],   # cropland
    [160, 60, 200],
    [60, 200, 200],
], dtype=np.uint8)


def colorize_class_map(class_map: np.ndarray) -> np.ndarray:
    """Map integer class ids to RGB colours."""
    cm = np.asarray(class_map).astype(int)
    cm = np.clip(cm, 0, len(CLASS_COLORS) - 1)
    return CLASS_COLORS[cm]


def overlay_class_map(image_rgb: np.ndarray, class_map: np.ndarray,
                      alpha: float = 0.45) -> np.ndarray:
    """Blend a colourised class map over the source image."""
    base = np.asarray(image_rgb)
    if base.ndim == 2:
        base = np.stack([base] * 3, axis=-1)
    base = base.astype(np.float32)
    colors = colorize_class_map(class_map).astype(np.float32)
    if colors.shape[:2] != base.shape[:2]:
        from app.geospatial.resampling import _resize_band

        colors = np.stack([
            _resize_band(colors[..., c], base.shape[0], base.shape[1], "nearest")
            for c in range(3)
        ], axis=-1)
    blended = (1 - alpha) * base + alpha * colors
    return np.clip(blended, 0, 255).astype(np.uint8)


def save_segmentation(image_rgb: np.ndarray, class_map: np.ndarray,
                      out_path: str | Path) -> str:
    from PIL import Image

    canvas = overlay_class_map(image_rgb, class_map)
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(canvas).save(path)
    return str(path)
