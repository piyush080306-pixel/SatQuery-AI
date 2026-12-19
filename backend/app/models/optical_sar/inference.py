"""Optical-SAR fusion post-processing helpers."""
from __future__ import annotations

from typing import Any

import numpy as np


def class_map_from_probabilities(prob: np.ndarray, classes: list[str]) -> np.ndarray:
    """(C,H,W) probabilities -> (H,W) integer class map."""
    return np.asarray(prob).argmax(0).astype(np.uint8)


def class_fractions(class_map: np.ndarray, classes: list[str]) -> dict[str, float]:
    total = int(class_map.size) or 1
    return {
        cls: round(float((class_map == i).sum()) / total, 6)
        for i, cls in enumerate(classes)
    }


def compare_modalities(fused: np.ndarray, optical: np.ndarray, sar: np.ndarray) -> dict[str, Any]:
    """Report where fusion disagrees with either single modality.

    This is descriptive evidence only; it does not claim the fused map is
    ground truth.
    """
    f = np.asarray(fused).argmax(0)
    o = np.asarray(optical).argmax(0)
    s = np.asarray(sar).argmax(0)
    total = f.size or 1
    return {
        "fusion_vs_optical_disagreement": round(float((f != o).mean()), 6),
        "fusion_vs_sar_disagreement": round(float((f != s).mean()), 6),
        "optical_vs_sar_disagreement": round(float((o != s).mean()), 6),
        "pixels_compared": int(total),
    }
