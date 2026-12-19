"""Report generation orchestration."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.database import models
from app.database.repositories import AnalysisRepository, ImageRepository, TraceRepository
from app.reports.pdf_generator import generate_json, generate_pdf
from app.reports.report_templates import build_report_context

logger = get_logger(__name__)


def _image_dict(image: models.SatelliteImage) -> dict[str, Any]:
    return {
        "id": image.id, "filename": image.filename, "modality": image.modality,
        "width": image.width, "height": image.height, "band_count": image.band_count,
        "crs": image.crs, "resolution": image.resolution,
        "acquisition_date": image.acquisition_date.isoformat() if image.acquisition_date else None,
        "format": image.format,
    }


def build_context_for_analysis(db: Session, analysis_id: str) -> dict[str, Any]:
    analysis = AnalysisRepository(db).get(analysis_id)
    if analysis is None:
        raise NotFoundError(f"Analysis '{analysis_id}' not found.")

    images = ImageRepository(db)
    image_dicts = []
    for image_id in analysis.input_image_ids or []:
        img = images.get(image_id) or images.get_by_filename(image_id)
        if img is not None:
            image_dicts.append(_image_dict(img))

    trace = TraceRepository(db).get_for_analysis(analysis_id)
    trace_dict = None
    model_versions: dict[str, str] = {}
    if trace is not None:
        trace_dict = {
            "execution_id": analysis.execution_id,
            "steps": trace.execution_steps or [],
            "duration_ms": trace.execution_duration_ms,
        }
        model_versions = {k: str(v) for k, v in (trace.model_versions or {}).items()}

    return build_report_context(
        analysis={
            "id": analysis.id, "execution_id": analysis.execution_id,
            "query": analysis.query, "task_type": analysis.task_type,
            "status": analysis.status, "result": analysis.result,
            "confidence": analysis.confidence, "warnings": analysis.warnings,
            "errors": analysis.errors, "created_at": analysis.created_at,
            "completed_at": analysis.completed_at,
            "processing_duration_ms": analysis.processing_duration_ms,
            "selected_models": analysis.selected_models,
        },
        images=image_dicts,
        trace=trace_dict,
        model_versions=model_versions,
    )


def generate_report(db: Session, analysis_id: str, fmt: str = "PDF") -> models.Report:
    ctx = build_context_for_analysis(db, analysis_id)
    reports_dir = Path(settings.REPORTS_DIR)
    reports_dir.mkdir(parents=True, exist_ok=True)
    stem = f"satquery_report_{analysis_id[:8]}"

    if fmt.upper() == "JSON":
        path = generate_json(ctx, reports_dir / f"{stem}.json")
    else:
        path = generate_pdf(ctx, reports_dir / f"{stem}.pdf")

    report = models.Report(analysis_id=analysis_id, report_path=path, report_format=fmt.upper())
    db.add(report)
    db.flush()
    logger.info("report_generated", analysis_id=analysis_id, format=fmt, path=path)
    return report
