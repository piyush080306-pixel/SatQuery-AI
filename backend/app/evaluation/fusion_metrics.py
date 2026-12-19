"""Optical-SAR fusion evaluation metrics."""
from __future__ import annotations

from typing import Any

import numpy as np

from app.evaluation.change_metrics import confusion


def classification_metrics(pred: np.ndarray, target: np.ndarray) -> dict[str, float]:
    """Binary or multiclass accuracy/precision/recall/F1 (macro)."""
    p = np.asarray(pred).ravel()
    t = np.asarray(target).ravel()
    classes = np.unique(np.concatenate([p, t])) if p.size else np.array([0])
    acc = float((p == t).mean()) if p.size else 0.0
    precisions, recalls, f1s = [], [], []
    for c in classes:
        pc, tc = p == c, t == c
        tp = int(np.logical_and(pc, tc).sum())
        fp = int(np.logical_and(pc, ~tc).sum())
        fn = int(np.logical_and(~pc, tc).sum())
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        precisions.append(prec); recalls.append(rec); f1s.append(f1)
    return {
        "accuracy": round(acc, 6),
        "precision_macro": round(float(np.mean(precisions)), 6),
        "recall_macro": round(float(np.mean(recalls)), 6),
        "f1_macro": round(float(np.mean(f1s)), 6),
        "num_classes": int(len(classes)),
    }


def segmentation_iou(pred: np.ndarray, target: np.ndarray, num_classes: int) -> dict[str, Any]:
    ious = {}
    for c in range(num_classes):
        pc, tc = np.asarray(pred) == c, np.asarray(target) == c
        inter = int(np.logical_and(pc, tc).sum())
        union = int(np.logical_or(pc, tc).sum())
        ious[f"iou_class_{c}"] = round(inter / union, 6) if union else None
    valid = [v for v in ious.values() if v is not None]
    return {**ious, "miou": round(float(np.mean(valid)), 6) if valid else None}


def fusion_metrics(pred: np.ndarray, target: np.ndarray, num_classes: int) -> dict[str, Any]:
    return {**classification_metrics(pred, target), **segmentation_iou(pred, target, num_classes)}
