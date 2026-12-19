"""Bounding-box overlay rendering."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)

_PALETTE = [(0, 200, 255), (255, 90, 90), (120, 255, 120), (255, 200, 60),
            (200, 120, 255), (255, 140, 0), (0, 255, 180)]


def draw_boxes(image_rgb: np.ndarray, detections: list[dict[str, Any]],
               out_path: str | Path | None = None) -> np.ndarray:
    """Draw bounding boxes on a copy of ``image_rgb`` (H,W,3 uint8)."""
    canvas = np.asarray(image_rgb).copy()
    if canvas.ndim == 2:
        canvas = np.stack([canvas] * 3, axis=-1)
    h, w = canvas.shape[:2]

    try:
        import cv2
        for i, det in enumerate(detections):
            box = det.get("box") or {}
            x1 = int(max(0, min(w - 1, box.get("x_min", 0))))
            y1 = int(max(0, min(h - 1, box.get("y_min", 0))))
            x2 = int(max(0, min(w - 1, box.get("x_max", 0))))
            y2 = int(max(0, min(h - 1, box.get("y_max", 0))))
            if x2 <= x1 or y2 <= y1:
                continue
            color = _PALETTE[i % len(_PALETTE)]
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
            label = str(det.get("label", "object"))
            if det.get("score") is not None:
                label += f" {det['score']:.2f}"
            cv2.putText(canvas, label, (x1, max(12, y1 - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
    except Exception as exc:  # pragma: no cover
        logger.warning("box_render_fallback", error=str(exc))
        for det in detections:
            box = det.get("box") or {}
            x1, y1 = int(box.get("x_min", 0)), int(box.get("y_min", 0))
            x2, y2 = int(box.get("x_max", 0)), int(box.get("y_max", 0))
            if x2 <= x1 or y2 <= y1:
                continue
            canvas[y1:y1 + 2, x1:x2] = 255
            canvas[y2 - 2:y2, x1:x2] = 255
            canvas[y1:y2, x1:x1 + 2] = 255
            canvas[y1:y2, x2 - 2:x2] = 255

    if out_path:
        _save(canvas, out_path)
    return canvas


def _save(canvas: np.ndarray, out_path: str | Path) -> None:
    from PIL import Image

    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(canvas.astype(np.uint8)).save(path)
