"""Workflow planner.

Turns a classified task plus analysed inputs into an ordered execution plan:
which specialist model(s) to use, which preprocessing/tool steps to run, and
whether the plan is actually executable given current model availability.

The planner consults the registry so it never plans a step that cannot run
without flagging it as UNAVAILABLE.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.agents.input_analyzer import InputAnalysis
from app.models.registry import ModelRegistry


@dataclass
class PlanStep:
    tool: str
    kind: str            # "preprocess" | "model" | "postprocess" | "validate"
    model: str | None = None
    available: bool = True
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"tool": self.tool, "kind": self.kind, "model": self.model,
                "available": self.available, "reason": self.reason}


@dataclass
class ExecutionPlan:
    task: str
    steps: list[PlanStep] = field(default_factory=list)
    selected_models: list[str] = field(default_factory=list)
    executable: bool = True
    unavailable_models: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task, "steps": [s.to_dict() for s in self.steps],
            "selected_models": self.selected_models, "executable": self.executable,
            "unavailable_models": self.unavailable_models, "warnings": self.warnings,
        }


_TASK_STEPS: dict[str, list[tuple[str, str, str | None]]] = {
    "SINGLE_IMAGE_VQA": [
        ("metadata_validator", "validate", None),
        ("image_preprocessor", "preprocess", None),
        ("remote_sensing_vqa", "model", "GeoChat-VLM"),
        ("evidence_validator", "validate", None),
    ],
    "IMAGE_CAPTIONING": [
        ("metadata_validator", "validate", None),
        ("image_preprocessor", "preprocess", None),
        ("rs_captioner", "model", "RS-Captioner"),
        ("evidence_validator", "validate", None),
    ],
    "TEXT_GROUNDED_DETECTION": [
        ("query_analyzer", "validate", None),
        ("image_preprocessor", "preprocess", None),
        ("geochat_grounding", "model", "GeoChat-Grounding"),
        ("annotator", "postprocess", None),
        ("evidence_validator", "validate", None),
    ],
    "BI_TEMPORAL_CHANGE": [
        ("pair_validator", "validate", None),
        ("image_alignment", "preprocess", None),
        ("siamese_unet", "model", "Siamese-U-Net"),
        ("change_map_generator", "postprocess", None),
        ("evidence_validator", "validate", None),
    ],
    "OPTICAL_SAR_FUSION": [
        ("modality_checker", "validate", None),
        ("dual_preprocessor", "preprocess", None),
        ("fusion_network", "model", "DualEncoder-FusionNet"),
        ("evidence_validator", "validate", None),
    ],
    "AGENTIC_QUERY": [],
}


def plan_workflow(task: str, inputs: InputAnalysis, registry: ModelRegistry) -> ExecutionPlan:
    plan = ExecutionPlan(task=task)
    template = _TASK_STEPS.get(task, [])

    for tool, kind, model_name in template:
        step = PlanStep(tool=tool, kind=kind, model=model_name)
        if kind == "model" and model_name:
            model = registry.get(model_name)
            if model is None:
                step.available = False
                step.reason = f"model '{model_name}' is not registered"
            elif not model.is_available():
                step.available = False
                step.reason = model.load_error or "checkpoint/dependency unavailable"
            else:
                plan.selected_models.append(model_name)
        plan.steps.append(step)

    for step in plan.steps:
        if step.kind == "model" and not step.available:
            plan.unavailable_models.append(step.model or step.tool)

    if plan.unavailable_models:
        plan.executable = False
        plan.warnings.append(
            "Required model(s) unavailable: " + ", ".join(plan.unavailable_models)
        )

    if not template:
        plan.executable = False
        plan.warnings.append(f"No workflow template defined for task '{task}'.")

    return plan
