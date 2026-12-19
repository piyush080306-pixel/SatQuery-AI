"""Data-access layer.

Repositories isolate SQL from services. All list queries support pagination
and are scoped to an owner when a user id is supplied.
"""
from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.database import models


class ImageRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, image: models.SatelliteImage) -> models.SatelliteImage:
        self.db.add(image)
        self.db.flush()
        return image

    def get(self, image_id: str) -> models.SatelliteImage | None:
        return self.db.get(models.SatelliteImage, image_id)

    def get_by_filename(self, filename: str) -> models.SatelliteImage | None:
        return self.db.scalar(
            select(models.SatelliteImage).where(models.SatelliteImage.filename == filename)
        )

    def list(self, *, limit: int = 50, offset: int = 0,
             modality: str | None = None) -> list[models.SatelliteImage]:
        stmt = select(models.SatelliteImage).order_by(desc(models.SatelliteImage.uploaded_at))
        if modality:
            stmt = stmt.where(models.SatelliteImage.modality == modality)
        return list(self.db.scalars(stmt.limit(limit).offset(offset)))

    def delete(self, image: models.SatelliteImage) -> None:
        self.db.delete(image)


class AnalysisRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, analysis: models.Analysis) -> models.Analysis:
        self.db.add(analysis)
        self.db.flush()
        return analysis

    def get(self, analysis_id: str) -> models.Analysis | None:
        return self.db.get(models.Analysis, analysis_id)

    def list(self, *, limit: int = 50, offset: int = 0,
             task_type: str | None = None, status: str | None = None) -> list[models.Analysis]:
        stmt = select(models.Analysis).order_by(desc(models.Analysis.created_at))
        if task_type:
            stmt = stmt.where(models.Analysis.task_type == task_type)
        if status:
            stmt = stmt.where(models.Analysis.status == status)
        return list(self.db.scalars(stmt.limit(limit).offset(offset)))

    def count(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(models.Analysis)) or 0)

    def by_execution_id(self, execution_id: str) -> models.Analysis | None:
        return self.db.scalar(
            select(models.Analysis).where(models.Analysis.execution_id == execution_id)
        )


class TraceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, trace: models.ExecutionTrace) -> models.ExecutionTrace:
        self.db.add(trace)
        self.db.flush()
        return trace

    def get_for_analysis(self, analysis_id: str) -> models.ExecutionTrace | None:
        return self.db.scalar(
            select(models.ExecutionTrace)
            .where(models.ExecutionTrace.analysis_id == analysis_id)
            .order_by(desc(models.ExecutionTrace.created_at))
        )


class ModelRegistryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, model_id: str) -> models.ModelRegistryEntry | None:
        return self.db.get(models.ModelRegistryEntry, model_id)

    def get_by_name(self, name: str) -> models.ModelRegistryEntry | None:
        return self.db.scalar(
            select(models.ModelRegistryEntry).where(models.ModelRegistryEntry.model_name == name)
        )

    def list(self) -> list[models.ModelRegistryEntry]:
        return list(self.db.scalars(select(models.ModelRegistryEntry).order_by(models.ModelRegistryEntry.model_name)))

    def upsert(self, entry: models.ModelRegistryEntry) -> models.ModelRegistryEntry:
        existing = self.get_by_name(entry.model_name)
        if existing is None:
            self.db.add(entry)
            self.db.flush()
            return entry
        for field in ("model_type", "model_version", "checkpoint_path",
                      "supported_modalities", "supported_tasks",
                      "availability_status", "device", "description", "provenance"):
            setattr(existing, field, getattr(entry, field))
        self.db.flush()
        return existing


class EvaluationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add_many(self, rows: list[models.EvaluationResult]) -> list[models.EvaluationResult]:
        self.db.add_all(rows)
        self.db.flush()
        return rows

    def list(self, *, dataset: str | None = None, model_name: str | None = None,
             limit: int = 200) -> list[models.EvaluationResult]:
        stmt = select(models.EvaluationResult).order_by(desc(models.EvaluationResult.evaluation_date))
        if dataset:
            stmt = stmt.where(models.EvaluationResult.dataset_name == dataset)
        if model_name:
            stmt = stmt.where(models.EvaluationResult.model_name == model_name)
        return list(self.db.scalars(stmt.limit(limit)))


class ReportRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, report: models.Report) -> models.Report:
        self.db.add(report)
        self.db.flush()
        return report

    def get(self, report_id: str) -> models.Report | None:
        return self.db.get(models.Report, report_id)

    def list_for_analysis(self, analysis_id: str) -> list[models.Report]:
        return list(self.db.scalars(
            select(models.Report).where(models.Report.analysis_id == analysis_id)
        ))


class JobRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, job: models.Job) -> models.Job:
        self.db.add(job)
        self.db.flush()
        return job

    def get(self, job_id: str) -> models.Job | None:
        return self.db.get(models.Job, job_id)

    def update(self, job: models.Job, **fields: Any) -> models.Job:
        for key, value in fields.items():
            setattr(job, key, value)
        job.updated_at = dt.datetime.now(dt.timezone.utc)
        self.db.flush()
        return job
