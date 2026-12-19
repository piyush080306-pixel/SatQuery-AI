"""Direct analysis endpoints (single-image and pairwise)."""
from __future__ import annotations

from fastapi import APIRouter

from app.core.logging import get_logger
from app.database.schemas import (
    AnalysisResult,
    CaptionRequest,
    ChangeDetectionRequest,
    GroundingRequest,
    OpticalSARRequest,
    VQARequest,
)
from app.dependencies import CurrentUser, DbSession
from app.services import analysis_service

logger = get_logger(__name__)

router = APIRouter(prefix="/analyze", tags=["analysis"])


@router.post("/vqa", response_model=AnalysisResult, summary="Visual question answering")
def analyze_vqa(payload: VQARequest, db: DbSession, user: CurrentUser) -> AnalysisResult:
    return analysis_service.run_vqa(
        db, payload.image_id, payload.question, user_id=user.id if user else None
    )


@router.post("/caption", response_model=AnalysisResult, summary="Image captioning")
def analyze_caption(payload: CaptionRequest, db: DbSession, user: CurrentUser) -> AnalysisResult:
    return analysis_service.run_caption(
        db, payload.image_id, detailed=payload.detailed, user_id=user.id if user else None
    )


@router.post("/grounding", response_model=AnalysisResult, summary="Text-guided grounding")
def analyze_grounding(payload: GroundingRequest, db: DbSession, user: CurrentUser) -> AnalysisResult:
    return analysis_service.run_grounding(
        db, payload.image_id, payload.query, user_id=user.id if user else None
    )


@router.post("/change-detection", response_model=AnalysisResult,
             summary="Bi-temporal change detection")
def analyze_change(payload: ChangeDetectionRequest, db: DbSession,
                   user: CurrentUser) -> AnalysisResult:
    return analysis_service.run_change_detection(
        db, payload.image_id_a, payload.image_id_b,
        threshold=payload.threshold, classify_semantics=payload.classify_semantics,
        model_name=payload.model_name,
        user_id=user.id if user else None,
    )


@router.post("/optical-sar", response_model=AnalysisResult,
             summary="Optical-SAR cross-modal fusion")
def analyze_optical_sar(payload: OpticalSARRequest, db: DbSession,
                        user: CurrentUser) -> AnalysisResult:
    return analysis_service.run_optical_sar(
        db, payload.optical_image_id, payload.sar_image_id,
        task=payload.task, user_id=user.id if user else None,
    )
