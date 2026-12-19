"""Confidence handling.

The single rule this module enforces: **never invent a confidence value**.

It only ever returns a number when a model produced a genuine probability-like
quantity (softmax/segmentation probabilities, detection scores, calibrated
outputs). Otherwise it returns ``None`` together with a human-readable basis
explaining why confidence is unavailable.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from app.models.base_model import ModelOutput


def confidence_from_output(output: ModelOutput) -> tuple[float | None, str | None]:
    """Return (confidence, basis) taken directly from the model output."""
    if output.confidence is None:
        return None, output.confidence_basis or "model did not expose a confidence value"
    value = float(output.confidence)
    if not (0.0 <= value <= 1.0):
        # A probability-like confidence outside [0,1] is not trustworthy.
        return None, f"model returned an out-of-range confidence ({value}); rejected"
    return round(value, 6), output.confidence_basis


def confidence_from_probability_map(prob_map: np.ndarray,
                                    threshold: float = 0.5) -> tuple[float | None, str]:
    """Confidence for a segmentation-style probability map.

    Uses the mean distance of probabilities from the decision threshold,
    normalised to [0,1] — a genuine, computable quantity. This is *model*
    confidence, not factual certainty.
    """
    probs = np.asarray(prob_map, dtype=np.float64)
    finite = probs[np.isfinite(probs)]
    if finite.size == 0:
        return None, "empty probability map"
    margin = np.abs(finite - threshold)
    normaliser = max(threshold, 1 - threshold)
    value = float(margin.mean() / normaliser)
    return round(min(max(value, 0.0), 1.0), 6), "mean probability margin from decision threshold"


def is_calibrated(output: ModelOutput) -> bool:
    """Whether the model claims calibrated confidence in its provenance."""
    provenance = output.data.get("calibrated") if isinstance(output.data, dict) else None
    return bool(provenance)


def aggregate_confidence(per_model: list[tuple[float | None, str | None]]) -> tuple[float | None, str]:
    """Combine confidences across models; returns None if none are available."""
    values = [v for v, _ in per_model if v is not None]
    if not values:
        bases = "; ".join(b for _, b in per_model if b)
        return None, bases or "no model exposed a confidence value"
    return round(sum(values) / len(values), 6), "mean of available model confidences"
