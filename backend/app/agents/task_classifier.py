"""Task classifier.

Combines the query analysis with the input analysis to decide the analytical
task. The rules are explicit and ordered so the decision is reproducible and
auditable; the reason is recorded in the execution trace.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.agents.input_analyzer import InputAnalysis
from app.agents.query_analyzer import QueryAnalysis


@dataclass
class TaskClassification:
    task: str
    reason: str
    confidence: str
    compatible: bool = True
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task, "reason": self.reason, "confidence": self.confidence,
            "compatible": self.compatible, "warnings": self.warnings,
        }


def classify_task(query: QueryAnalysis, inputs: InputAnalysis) -> TaskClassification:
    warnings: list[str] = []

    # 1. Optical + SAR pair -> fusion (regardless of query, this is the only
    #    meaningful joint analysis available for that input combination).
    if inputs.is_optical_sar_pair and inputs.image_count >= 2:
        if query.task not in {"OPTICAL_SAR_FUSION", "BI_TEMPORAL_CHANGE"} or query.signals.get("mentions_multimodal"):
            return TaskClassification(
                "OPTICAL_SAR_FUSION",
                "input contains one optical and one SAR image; routing to cross-modal fusion",
                "high",
            )
        return TaskClassification(
            "OPTICAL_SAR_FUSION",
            "optical+SAR pair present; fusion is the applicable joint workflow",
            "high",
        )

    # 2. Two or more images without a SAR image -> bi-temporal change.
    if inputs.image_count >= 2 and not inputs.is_optical_sar_pair:
        if query.task == "OPTICAL_SAR_FUSION":
            return TaskClassification(
                "BI_TEMPORAL_CHANGE",
                "fusion requested but no SAR image supplied; falling back to bi-temporal change",
                "medium", warnings=["Fusion requires an optical image and a SAR image."],
            )
        return TaskClassification(
            "BI_TEMPORAL_CHANGE",
            f"{inputs.image_count} images supplied; treating as bi-temporal comparison",
            "high",
        )

    # 3. Single image -> query-driven.
    if inputs.image_count == 1:
        if query.task in {"BI_TEMPORAL_CHANGE", "OPTICAL_SAR_FUSION"}:
            return TaskClassification(
                "SINGLE_IMAGE_VQA",
                f"{query.task} requires at least two images; downgraded to single-image VQA",
                "medium",
                warnings=[f"{query.task} needs two images but only one was supplied."],
            )
        return TaskClassification(query.task, f"single image + query intent '{query.task}'",
                                  query.task_confidence)

    # 4. No images.
    return TaskClassification(
        "AGENTIC_QUERY",
        "no usable image supplied; no analysis task can be executed",
        "high", compatible=False,
        warnings=["At least one valid image is required for analysis."],
    )
