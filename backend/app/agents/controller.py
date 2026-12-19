"""Agentic controller.

The central intelligence layer. Given a natural-language query and image
identifiers it:

1. analyses the query intent,
2. analyses the supplied inputs,
3. classifies the task,
4. plans a workflow and selects specialist models,
5. executes the plan,
6. integrates and validates the evidence,
7. returns the result together with an auditable execution trace.

The controller deliberately does **not** run every model: it selects the one
workflow that matches the inputs and intent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.agents.execution_trace import ExecutionTrace
from app.agents.input_analyzer import InputAnalysis, analyze_inputs
from app.agents.query_analyzer import QueryAnalysis, analyze_query
from app.agents.result_integrator import integrate
from app.agents.task_classifier import TaskClassification, classify_task
from app.agents.tool_executor import execute_plan
from app.agents.workflow_planner import ExecutionPlan, plan_workflow
from app.core.logging import get_logger
from app.database.schemas import AnalysisResult
from app.models.registry import get_registry

logger = get_logger(__name__)


@dataclass
class AgentDecision:
    query_analysis: QueryAnalysis
    input_analysis: InputAnalysis
    classification: TaskClassification
    plan: ExecutionPlan
    result: AnalysisResult | None = None
    extra_warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query_analysis": self.query_analysis.to_dict(),
            "input_analysis": self.input_analysis.to_dict(),
            "classification": self.classification.to_dict(),
            "plan": self.plan.to_dict(),
            "result": self.result.model_dump(mode="json") if self.result else None,
            "warnings": self.extra_warnings,
        }


def run_agent(db: Session, query: str, image_ids: list[str],
              *, user_id: str | None = None) -> AgentDecision:
    """Run the full agentic pipeline and return the decision + result."""
    registry = get_registry()

    query_analysis = analyze_query(query)
    input_analysis = analyze_inputs(db, image_ids)
    classification = classify_task(query_analysis, input_analysis)
    plan = plan_workflow(classification.task, input_analysis, registry)

    decision = AgentDecision(
        query_analysis=query_analysis,
        input_analysis=input_analysis,
        classification=classification,
        plan=plan,
    )

    if not classification.compatible or not input_analysis.image_ids:
        trace = ExecutionTrace(classification.task).finalize("FAILED")
        trace.skip("tool_executor", "no valid input images")
        decision.result = integrate(
            task=classification.task, trace_dict=trace.to_dict(), model_outputs=[],
            query=query, status="FAILED", answer=None,
            warnings=classification.warnings,
            errors=["No valid input images were supplied for analysis."],
        )
        return decision

    parameters: dict[str, Any] = dict(query_analysis.explicit_parameters)
    if query_analysis.referenced_objects:
        parameters["object_query"] = query_analysis.referenced_objects[0]

    try:
        decision.result = execute_plan(db, plan, input_analysis, query,
                                       user_id=user_id, parameters=parameters)
    except Exception as exc:  # pragma: no cover - defensive
        logger.error("agent_execution_failed", error=str(exc))
        trace = ExecutionTrace(classification.task).finalize("FAILED")
        trace.fail("tool_executor", str(exc))
        decision.result = integrate(
            task=classification.task, trace_dict=trace.to_dict(), model_outputs=[],
            query=query, status="FAILED", answer=None,
            errors=[f"Execution failed: {exc}"],
        )

    return decision
