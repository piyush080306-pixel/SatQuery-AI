"""Agentic query endpoint and execution monitor."""
from __future__ import annotations

from fastapi import APIRouter, status

from app.agents.controller import run_agent
from app.core.logging import get_logger
from app.database import models
from app.database.repositories import JobRepository
from app.database.schemas import AgentQueryRequest, AgentQueryResponse, JobRead
from app.dependencies import CurrentUser, DbSession
from app.services import history_service
from app.workers.analysis_tasks import enqueue_agent_job

logger = get_logger(__name__)

router = APIRouter(tags=["agent"])


@router.post("/agent/query", response_model=AgentQueryResponse,
             status_code=status.HTTP_200_OK,
             summary="Run the agentic controller on a natural-language query")
def agent_query(payload: AgentQueryRequest, db: DbSession,
                user: CurrentUser) -> AgentQueryResponse:
    user_id = user.id if user else None

    if payload.background:
        job = models.Job(job_type="agent_query", status="QUEUED", progress=0.0,
                         message="queued")
        JobRepository(db).add(job)
        db.commit()
        db.refresh(job)
        enqueue_agent_job(job.id, payload.query, payload.image_ids, user_id)
        return AgentQueryResponse(job=JobRead.model_validate(job), result=None)

    decision = run_agent(db, payload.query, payload.image_ids, user_id=user_id)
    db.commit()
    return AgentQueryResponse(job=None, result=decision.result)


@router.get("/executions/{execution_id}", summary="Execution status")
def get_execution(execution_id: str, db: DbSession) -> dict:
    return history_service.get_execution_status(db, execution_id)


@router.get("/executions/{execution_id}/trace", summary="Observable execution trace")
def get_execution_trace(execution_id: str, db: DbSession) -> dict:
    return history_service.get_trace(db, execution_id)
