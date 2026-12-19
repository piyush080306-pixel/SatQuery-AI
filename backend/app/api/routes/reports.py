"""Report generation and download endpoints."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, status
from fastapi.responses import FileResponse

from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.database.repositories import ReportRepository
from app.database.schemas import ReportGenerateRequest, ReportRead
from app.dependencies import DbSession
from app.reports.report_generator import generate_report

logger = get_logger(__name__)

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/generate", response_model=ReportRead,
             status_code=status.HTTP_201_CREATED, summary="Generate an analysis report")
def create_report(payload: ReportGenerateRequest, db: DbSession) -> ReportRead:
    report = generate_report(db, payload.analysis_id, payload.format)
    db.commit()
    db.refresh(report)
    return ReportRead.model_validate(report)


@router.get("/{report_id}", summary="Download a generated report")
def download_report(report_id: str, db: DbSession):
    report = ReportRepository(db).get(report_id)
    if report is None:
        raise NotFoundError(f"Report '{report_id}' not found.")
    if not report.report_path:
        raise ValidationError("Report has no file path recorded.")

    path = Path(report.report_path)
    if not path.exists():
        raise NotFoundError("Report file is no longer present on disk.")

    media_type = "application/pdf" if path.suffix.lower() == ".pdf" else "application/json"
    return FileResponse(str(path), media_type=media_type, filename=path.name)


@router.get("", response_model=list[ReportRead], summary="List reports for an analysis")
def list_reports(db: DbSession, analysis_id: str) -> list[ReportRead]:
    rows = ReportRepository(db).list_for_analysis(analysis_id)
    return [ReportRead.model_validate(r) for r in rows]
