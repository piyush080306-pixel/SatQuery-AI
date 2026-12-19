"""Change-detection post-processing helpers."""
from __future__ import annotations

from typing import Any

import numpy as np


def apply_threshold(probability_map: np.ndarray, threshold: float) -> np.ndarray:
    """Binary change mask from a probability map."""
    return (np.asarray(probability_map) >= float(threshold)).astype(np.uint8)


def connected_components(mask: np.ndarray, min_area: int = 16) -> list[dict[str, Any]]:
    """Label change regions, dropping specks smaller than ``min_area`` pixels."""
    try:
        import cv2
    except Exception:  # pragma: no cover
        return []
    n, labels, stats, centroids = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    regions: list[dict[str, Any]] = []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < min_area:
            continue
        regions.append({
            "id": i,
            "bbox": {"x": int(x), "y": int(y), "width": int(w), "height": int(h)},
            "area_pixels": int(area),
            "centroid": {"x": float(centroids[i][0]), "y": float(centroids[i][1])},
        })
    regions.sort(key=lambda r: r["area_pixels"], reverse=True)
    return regions


def change_statistics(probability_map: np.ndarray, mask: np.ndarray,
                      resolution_m: float | None = None) -> dict[str, Any]:
    """Summarise a change map. Area is only reported when resolution is known."""
    probs = np.asarray(probability_map)
    mask = np.asarray(mask)
    valid = np.isfinite(probs)
    valid_pixels = int(valid.sum())
    changed = int(mask.sum())
    stats: dict[str, Any] = {
        "valid_pixels": valid_pixels,
        "changed_pixels": changed,
        "change_fraction_of_valid": round(changed / valid_pixels, 6) if valid_pixels else 0.0,
        "mean_probability": round(float(probs[valid].mean()), 6) if valid_pixels else None,
        "max_probability": round(float(probs[valid].max()), 6) if valid_pixels else None,
    }
    if resolution_m and valid_pixels:
        pixel_area_m2 = float(resolution_m) ** 2
        stats["pixel_area_m2"] = pixel_area_m2
        stats["changed_area_m2"] = round(changed * pixel_area_m2, 2)
        stats["changed_area_hectares"] = round(changed * pixel_area_m2 / 10_000.0, 4)
        stats["area_basis"] = f"resolution {resolution_m} m/px"
    else:
        stats["changed_area_m2"] = None
        stats["area_basis"] = "unavailable (spatial resolution unknown)"
    return stats
