"""Pydantic v2 request/response schemas for the public API."""
from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

# --------------------------------------------------------------------------- #
# Common
# --------------------------------------------------------------------------- #

TaskType = Literal[
    "SINGLE_IMAGE_VQA",
    "IMAGE_CAPTIONING",
    "TEXT_GROUNDED_DETECTION",
    "BI_TEMPORAL_CHANGE",
    "OPTICAL_SAR_FUSION",
    "AGENTIC_QUERY",
]

Modality = Literal["OPTICAL", "MULTISPECTRAL", "SAR", "UNKNOWN"]
ExecutionStatus = Literal["COMPLETED", "FAILED", "UNAVAILABLE", "SKIPPED", "RUNNING", "PENDING"]


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


# --------------------------------------------------------------------------- #
# Health
# --------------------------------------------------------------------------- #

class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    version: str
    environment: str
    database: dict[str, Any]
    redis: dict[str, Any]
    gpu: dict[str, Any]
    models: dict[str, Any]
    timestamp: dt.datetime


# --------------------------------------------------------------------------- #
# Images
# --------------------------------------------------------------------------- #

class Dimensions(BaseModel):
    width: int | None = None
    height: int | None = None


class ValidationInfo(BaseModel):
    valid: bool
    format: str
    modality: Modality
    dimensions: Dimensions
    bands: int | None = None
    crs: str | None = None
    resolution: float | None = None
    geospatial_metadata_available: bool = False
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class ImageMetadata(BaseModel):
    width: int | None = None
    height: int | None = None
    band_count: int | None = None
    dtype: str | None = None
    crs: str | None = None
    transform: list[float] | None = None
    bounds: dict[str, float] | None = None
    resolution: float | None = None
    nodata: float | None = None
    band_descriptions: list[str] = Field(default_factory=list)
    acquisition_date: str | None = None
    sensor: str | None = None
    tags: dict[str, Any] = Field(default_factory=dict)


class ImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    filename: str
    format: str
    modality: Modality
    width: int | None = None
    height: int | None = None
    band_count: int | None = None
    crs: str | None = None
    resolution: float | None = None
    acquisition_date: dt.date | None = None
    bounding_geometry: str | None = None
    metadata: dict[str, Any] | None = Field(default=None, validation_alias="metadata_json")
    storage_path: str | None = None
    checksum: str | None = None
    size_bytes: int | None = None
    uploaded_at: dt.datetime


class ImageUploadResponse(BaseModel):
    image: ImageRead
    validation: ValidationInfo


class ImagePairUploadResponse(BaseModel):
    images: list[ImageRead]
    pair_compatibility: dict[str, Any]


# --------------------------------------------------------------------------- #
# Analysis requests
# --------------------------------------------------------------------------- #

class VQARequest(BaseModel):
    image_id: str
    question: str = Field(min_length=1, max_length=2000)


class CaptionRequest(BaseModel):
    image_id: str
    detailed: bool = True


class GroundingRequest(BaseModel):
    image_id: str
    query: str = Field(min_length=1, max_length=500)


class ChangeDetectionRequest(BaseModel):
    image_id_a: str
    image_id_b: str
    threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    classify_semantics: bool = False
    model_name: Literal["Siamese-U-Net", "ChangeFormer"] = "Siamese-U-Net"


class OpticalSARRequest(BaseModel):
    optical_image_id: str
    sar_image_id: str
    task: str = "LAND_COVER"


class AgentQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    image_ids: list[str] = Field(default_factory=list)
    background: bool = False


# --------------------------------------------------------------------------- #
# Analysis responses
# --------------------------------------------------------------------------- #

class EvidenceItem(BaseModel):
    kind: Literal["text", "bbox", "mask", "change_map", "image", "geojson", "metric"]
    label: str
    detail: str | None = None
    value: Any | None = None
    artifact_path: str | None = None
    artifact_url: str | None = None


class ExecutionStep(BaseModel):
    tool: str
    status: ExecutionStatus
    detail: str | None = None
    duration_ms: float | None = None
    started_at: dt.datetime | None = None
    warnings: list[str] = Field(default_factory=list)


class ExecutionTraceRead(BaseModel):
    execution_id: str
    task: TaskType | str
    steps: list[ExecutionStep]
    selected_models: list[str]
    model_versions: dict[str, str] = Field(default_factory=dict)
    status: ExecutionStatus
    duration_ms: float | None = None
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)


class AnalysisResult(BaseModel):
    analysis_id: str | None = None
    execution_id: str | None = None
    task: TaskType | str
    status: ExecutionStatus
    query: str | None = None
    answer: str | None = None
    model: str | None = None
    selected_models: list[str] = Field(default_factory=list)
    model_versions: dict[str, str] = Field(default_factory=dict)
    confidence: float | None = None
    confidence_basis: str | None = None
    evidence: list[EvidenceItem] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    processing_duration_ms: int | None = None
    trace: ExecutionTraceRead | None = None


class AnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    query: str
    task_type: str
    status: str
    input_image_ids: list[str]
    selected_models: list[str]
    result: dict[str, Any] | None = None
    confidence: float | None = None
    warnings: list[str]
    errors: list[str] = Field(default_factory=list)
    processing_duration_ms: int | None = None
    execution_id: str | None = None
    created_at: dt.datetime
    completed_at: dt.datetime | None = None


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    analysis_id: str | None = None
    status: str
    job_type: str
    progress: float
    message: str | None = None
    created_at: dt.datetime
    updated_at: dt.datetime


class AgentQueryResponse(BaseModel):
    job: JobRead | None = None
    result: AnalysisResult | None = None


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #

class ModelInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    model_name: str
    model_type: str
    model_version: str
    checkpoint_path: str | None = None
    supported_modalities: list[str]
    supported_tasks: list[str]
    availability_status: str
    device: str
    description: str | None = None
    provenance: dict[str, Any] | None = None
    loaded: bool = False
    load_error: str | None = None


class ModelStatusResponse(BaseModel):
    device: dict[str, Any]
    total: int
    available: int
    unavailable: int
    loaded: int
    models: list[dict[str, Any]]


# --------------------------------------------------------------------------- #
# Evaluation
# --------------------------------------------------------------------------- #

class EvaluationRunRequest(BaseModel):
    dataset: str
    model_name: str
    split: str = "val"
    metrics: list[str] = Field(default_factory=list)
    limit: int | None = None
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)


class EvaluationResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dataset_name: str
    model_name: str
    metric_name: str
    metric_value: float | None = None
    split_name: str
    details: dict[str, Any] | None = None
    evaluation_date: dt.datetime


# --------------------------------------------------------------------------- #
# Reports
# --------------------------------------------------------------------------- #

class ReportGenerateRequest(BaseModel):
    analysis_id: str
    format: Literal["PDF", "JSON"] = "PDF"


class ReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    analysis_id: str
    report_path: str | None = None
    report_format: str
    generated_at: dt.datetime


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #

class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=120)
    email: str
    password: str = Field(min_length=8, max_length=200)


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
