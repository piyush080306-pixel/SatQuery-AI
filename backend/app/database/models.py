"""SQLAlchemy ORM models.

Cross-dialect by design:

* PostgreSQL (production) uses native ``ARRAY`` and PostGIS ``geometry``.
* SQLite (local development / CI) stores the same values as ``JSON`` text.

The frontend's Supabase schema is mirrored here so the API and the existing
React console share an identical data model.
"""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY as PG_ARRAY
from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON as SA_JSON

from app.database.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class StringArray(TypeDecorator):
    """``text[]`` on PostgreSQL, JSON array on other backends."""

    impl = SA_JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_ARRAY(Text))
        return dialect.type_descriptor(SA_JSON)

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return list(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return []
        return list(value)


class JSONType(TypeDecorator):
    """``jsonb`` on PostgreSQL, ``json`` elsewhere."""

    impl = SA_JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_JSONB)
        return dialect.type_descriptor(SA_JSON)


class GeometryType(TypeDecorator):
    """PostGIS geometry on PostgreSQL, WKT text elsewhere.

    Values are passed as WKT strings; the Postgres path wraps them with
    ``ST_GeomFromText`` so PostGIS stores a real geometry.
    """

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            try:
                from geoalchemy2 import Geometry  # type: ignore

                return dialect.type_descriptor(Geometry(geometry_type="GEOMETRY", srid=4326))
            except Exception:
                return dialect.type_descriptor(Text)
        return dialect.type_descriptor(Text)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            # geoalchemy2 returns a WKBElement; render as EWKT/WKT text.
            try:
                from geoalchemy2.shape import to_shape  # type: ignore

                return to_shape(value).wkt
            except Exception:
                return str(value)
        return str(value)


# --------------------------------------------------------------------------- #
# Tables
# --------------------------------------------------------------------------- #

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    username: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)

    images: Mapped[list["SatelliteImage"]] = relationship(back_populates="owner")
    analyses: Mapped[list["Analysis"]] = relationship(back_populates="owner")


class SatelliteImage(Base):
    __tablename__ = "satellite_images"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    filename: Mapped[str] = mapped_column(String(512), index=True)
    storage_path: Mapped[str | None] = mapped_column(String(1024))
    format: Mapped[str] = mapped_column(String(32), default="UNKNOWN")
    modality: Mapped[str] = mapped_column(String(32), default="UNKNOWN", index=True)
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    band_count: Mapped[int | None] = mapped_column(Integer)
    crs: Mapped[str | None] = mapped_column(String(128))
    resolution: Mapped[float | None] = mapped_column(Float)
    acquisition_date: Mapped[dt.date | None] = mapped_column(Date)
    bounding_geometry: Mapped[str | None] = mapped_column(GeometryType)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONType, default=dict)
    checksum: Mapped[str | None] = mapped_column(String(128))
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    uploaded_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)

    owner: Mapped[User | None] = relationship(back_populates="images")

    @property
    def metadata_(self) -> dict[str, Any]:
        return self.metadata_json or {}


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    query: Mapped[str] = mapped_column(Text, default="")
    task_type: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    input_image_ids: Mapped[list[str]] = mapped_column(StringArray, default=list)
    selected_models: Mapped[list[str]] = mapped_column(StringArray, default=list)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    confidence: Mapped[float | None] = mapped_column(Float)
    warnings: Mapped[list[str]] = mapped_column(StringArray, default=list)
    errors: Mapped[list[str]] = mapped_column(StringArray, default=list)
    processing_duration_ms: Mapped[int | None] = mapped_column(Integer)
    execution_id: Mapped[str | None] = mapped_column(String(64), index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)
    completed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))

    owner: Mapped[User | None] = relationship(back_populates="analyses")
    traces: Mapped[list["ExecutionTrace"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )
    reports: Mapped[list["Report"]] = relationship(
        back_populates="analysis", cascade="all, delete-orphan"
    )


class ExecutionTrace(Base):
    __tablename__ = "execution_traces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    analysis_id: Mapped[str] = mapped_column(String(36), ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    execution_steps: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list)
    model_versions: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    execution_duration_ms: Mapped[int | None] = mapped_column(Integer)
    warnings: Mapped[list[str]] = mapped_column(StringArray, default=list)
    errors: Mapped[list[str]] = mapped_column(StringArray, default=list)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)

    analysis: Mapped[Analysis] = relationship(back_populates="traces")


class ModelRegistryEntry(Base):
    __tablename__ = "model_registry"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    model_name: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    model_type: Mapped[str] = mapped_column(String(64))
    model_version: Mapped[str] = mapped_column(String(64), default="0.1")
    checkpoint_path: Mapped[str | None] = mapped_column(String(1024))
    supported_modalities: Mapped[list[str]] = mapped_column(StringArray, default=list)
    supported_tasks: Mapped[list[str]] = mapped_column(StringArray, default=list)
    availability_status: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE", index=True)
    device: Mapped[str] = mapped_column(String(32), default="auto")
    description: Mapped[str | None] = mapped_column(Text)
    provenance: Mapped[dict[str, Any] | None] = mapped_column(JSONType, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dataset_name: Mapped[str] = mapped_column(String(128), index=True)
    model_name: Mapped[str] = mapped_column(String(160), index=True)
    metric_name: Mapped[str] = mapped_column(String(64))
    metric_value: Mapped[float | None] = mapped_column(Float)
    split_name: Mapped[str] = mapped_column(String(32), default="val")
    details: Mapped[dict[str, Any] | None] = mapped_column(JSONType, default=dict)
    evaluation_date: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    analysis_id: Mapped[str] = mapped_column(String(36), ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    report_path: Mapped[str | None] = mapped_column(String(1024))
    report_format: Mapped[str] = mapped_column(String(16), default="PDF")
    generated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now)

    analysis: Mapped[Analysis] = relationship(back_populates="reports")


class Job(Base):
    """Background inference job tracking (Celery or in-process fallback)."""

    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    analysis_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("analyses.id", ondelete="CASCADE"))
    celery_task_id: Mapped[str | None] = mapped_column(String(64))
    job_type: Mapped[str] = mapped_column(String(64), default="analysis")
    status: Mapped[str] = mapped_column(String(32), default="QUEUED", index=True)
    progress: Mapped[float] = mapped_column(Float, default=0.0)
    message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=func.now())
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)
