"""Text-guided grounding metrics: IoU, Acc@0.5, Acc@0.7."""
from __future__ import annotations

from typing import Any


def box_iou(a: dict[str, float], b: dict[str, float]) -> float:
    ax1, ay1, ax2, ay2 = a["x_min"], a["y_min"], a["x_max"], a["y_max"]
    bx1, by1, bx2, by2 = b["x_min"], b["y_min"], b["x_max"], b["y_max"]
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def grounding_metrics(predictions: list[list[dict[str, float]]],
                      targets: list[list[dict[str, float]]]) -> dict[str, Any]:
    """Greedy best-match IoU and accuracy at 0.5 / 0.7 thresholds."""
    ious: list[float] = []
    correct_50 = correct_70 = 0
    for preds, gts in zip(predictions, targets):
        used: set[int] = set()
        for gt in gts:
            best_iou, best_j = 0.0, -1
            for j, pred in enumerate(preds):
                if j in used:
                    continue
                iou = box_iou(pred, gt)
                if iou > best_iou:
                    best_iou, best_j = iou, j
            if best_j >= 0:
                used.add(best_j)
            ious.append(best_iou)
            if best_iou >= 0.5:
                correct_50 += 1
            if best_iou >= 0.7:
                correct_70 += 1
    n = max(len(ious), 1)
    return {
        "mean_iou": round(sum(ious) / n, 6),
        "acc@0.5": round(correct_50 / n, 6),
        "acc@0.7": round(correct_70 / n, 6),
        "num_targets": len(ious),
    }
