"""Tool executor.

Maps a planned workflow onto concrete service calls. The planner decides
*what* should run; the executor runs it and returns the integrated result.
Execution is sequential and each tool's outcome is recorded by the analysis
service into the shared execution trace.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.agents.execution_trace import ExecutionTrace
from app.agents.input_analyzer import InputAnalysis
from app.agents.result_integrator import integrate
from app.agents.workflow_planner import ExecutionPlan
from app.core.logging import get_logger
from app.database.schemas import AnalysisResult
from app.services import analysis_service

logger = get_logger(__name__)


def execute_plan(db: Session, plan: ExecutionPlan, inputs: InputAnalysis,
                 query: str, *, user_id: str | None = None,
                 parameters: dict[str, Any] | None = None) -> AnalysisResult:
    """Execute ``plan`` and return the integrated result."""
    parameters = parameters or {}

    if not plan.executable and plan.unavailable_models:
        # Still attempt execution for tasks that can degrade (e.g. VQA on SAR),
        # but never for a completely missing workflow.
        logger.warning("plan_not_executable", task=plan.task,
                       unavailable=plan.unavailable_models)

    task = plan.task

    if task == "SINGLE_IMAGE_VQA":
        return analysis_service.run_vqa(db, inputs.image_ids[0], query, user_id=user_id)

    if task == "IMAGE_CAPTIONING":
        return analysis_service.run_caption(
            db, inputs.image_ids[0],
            detailed=bool(parameters.get("detailed", True)), user_id=user_id,
        )

    if task == "TEXT_GROUNDED_DETECTION":
        object_query = parameters.get("object_query") or query
        return analysis_service.run_grounding(db, inputs.image_ids[0], object_query,
                                              user_id=user_id)

    if task == "BI_TEMPORAL_CHANGE":
        a, b = inputs.image_ids[0], inputs.image_ids[1]
        return analysis_service.run_change_detection(
            db, a, b, threshold=float(parameters.get("threshold", 0.5)),
            classify_semantics=bool(parameters.get("classify_semantics", False)),
            user_id=user_id,
        )

    if task == "OPTICAL_SAR_FUSION":
        optical, sar = _split_optical_sar(db, inputs)
        return analysis_service.run_optical_sar(
            db, optical, sar, task=str(parameters.get("fusion_task", "LAND_COVER")),
            user_id=user_id,
        )

    # No executable task.
    trace = ExecutionTrace(task).finalize("FAILED")
    trace.skip("tool_executor", f"no workflow for task '{task}'")
    return integrate(
        task=task, trace_dict=trace.to_dict(), model_outputs=[], query=query,
        status="FAILED", answer=None,
        errors=[f"No workflow is defined for task '{task}'."],
    )


def _split_optical_sar(db: Session, inputs: InputAnalysis) -> tuple[str, str]:
    """Return (optical_id, sar_id) from the analysed inputs."""
    optical_id = sar_id = None
    for image_id in inputs.image_ids:
        image = analysis_service.load_image(db, image_id)
        if image.modality in {"OPTICAL", "MULTISPECTRAL"} and optical_id is None:
            optical_id = image.id
        elif image.modality == "SAR" and sar_id is None:
            sar_id = image.id
    if optical_id is None or sar_id is None:
        from app.core.exceptions import ValidationError

        raise ValidationError("Fusion requires one optical and one SAR image.")
    return optical_id, sar_id
