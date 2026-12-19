"""Change-detection evaluation metrics."""
from __future__ import annotations

from typing import Any

import numpy as np


def confusion(pred: np.ndarray, target: np.ndarray) -> dict[str, int]:
    p = np.asarray(pred).astype(bool).ravel()
    t = np.asarray(target).astype(bool).ravel()
    return {
        "tp": int(np.logical_and(p, t).sum()),
        "fp": int(np.logical_and(p, ~t).sum()),
        "fn": int(np.logical_and(~p, t).sum()),
        "tn": int(np.logical_and(~p, ~t).sum()),
    }


def change_metrics(pred: np.ndarray, target: np.ndarray) -> dict[str, float]:
    """Precision, recall, F1, IoU and overall accuracy for a change mask."""
    c = confusion(pred, target)
    tp, fp, fn, tn = c["tp"], c["fp"], c["fn"], c["tn"]
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    iou = tp / (tp + fp + fn) if (tp + fp + fn) else 0.0
    oa = (tp + tn) / max(tp + tn + fp + fn, 1)
    return {
        "precision": round(precision, 6), "recall": round(recall, 6),
        "f1": round(f1, 6), "iou": round(iou, 6), "overall_accuracy": round(oa, 6),
        **{f"count_{k}": v for k, v in c.items()},
    }
