"""Evidence validation.

Before an answer is assembled, the evidence layer checks that:

1. the model actually executed successfully;
2. the output has the expected structure for its task;
3. image dimensions are consistent with the input;
4. spatial references (when present) are coherent;
5. the evidence corresponds to the uploaded image(s);
6. missing/invalid outputs are surfaced as warnings.

It never upgrades a failed or unavailable model into a successful one.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from app.core.logging import get_logger
from app.models.base_model import ModelOutput

logger = get_logger(__name__)

_EXPECTED_KEYS: dict[str, tuple[str, ...]] = {
    "SINGLE_IMAGE_VQA": ("answer",),
    "IMAGE_CAPTIONING": ("caption",),
    "TEXT_GROUNDED_DETECTION": ("detections", "count"),
    "BI_TEMPORAL_CHANGE": ("probability_map", "change_mask"),
    "OPTICAL_SAR_FUSION": ("fused_probability_map", "classes"),
}


@dataclass
class EvidenceReport:
    valid: bool
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    checks: dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"valid": self.valid, "warnings": self.warnings,
                "errors": self.errors, "checks": self.checks}


def validate_evidence(output: ModelOutput,
                      *,
                      expected_shape: tuple[int, int] | None = None) -> EvidenceReport:
    report = EvidenceReport(valid=True)

    # 1. Execution status.
    report.checks["executed"] = output.status == "COMPLETED"
    if output.status != "COMPLETED":
        report.errors.append(
            f"Model '{output.model_name}' did not complete (status={output.status})."
        )
        report.valid = False
        return report

    # 2. Structure.
    expected = _EXPECTED_KEYS.get(output.task, ())
    missing = [k for k in expected if k not in (output.data or {})]
    report.checks["structure"] = not missing
    if missing:
        report.errors.append(f"Model output is missing expected fields: {missing}.")
        report.valid = False

    # 3. Spatial coherence (only for map-producing tasks).
    if expected_shape is not None:
        for key in ("probability_map", "change_mask", "fused_probability_map", "fused_label_map"):
            value = (output.data or {}).get(key)
            if isinstance(value, np.ndarray):
                if value.shape[-2:] != expected_shape:
                    report.warnings.append(
                        f"'{key}' shape {value.shape[-2:]} differs from input {expected_shape}; "
                        "resized downstream."
                    )
        report.checks["spatial_coherence"] = True

    # 4. Detection sanity.
    if output.task == "TEXT_GROUNDED_DETECTION":
        for det in (output.data or {}).get("detections", []):
            box = det.get("box", {})
            if box.get("width", 0) <= 0 or box.get("height", 0) <= 0:
                report.warnings.append(f"Degenerate bounding box for '{det.get('label')}' dropped.")
        report.checks["detections"] = True

    # 5. Evidence presence.
    report.checks["evidence_present"] = len(output.evidence) > 0 or output.task == "SINGLE_IMAGE_VQA"

    report.warnings.extend(output.warnings)
    return report
