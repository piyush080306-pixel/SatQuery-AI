"""Analysis service.

Executes each supported workflow end-to-end and persists the resulting
analysis + execution trace. This module is the single source of truth used by
both the direct REST endpoints and the agentic controller, so behaviour is
identical regardless of entry point.

Every workflow follows the same shape:

    load image(s) -> validate -> preprocess -> run model(s) -> validate
    evidence -> integrate result -> persist

If a required model is unavailable the workflow returns a structured
``UNAVAILABLE`` result. It never fabricates an output.
"""
from __future__ import annotations

import datetime as dt
import time
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.agents.execution_trace import ExecutionTrace
from app.agents.result_integrator import integrate
from app.config import settings
from app.core.exceptions import (
    InferenceError,
    IncompatibleImagesError,
    ModelUnavailableError,
    NotFoundError,
)
from app.core.logging import get_logger
from app.database import models
from app.database.schemas import AnalysisResult
from app.evidence.change_map_generator import save_change_artifacts
from app.evidence.confidence_estimator import confidence_from_output
from app.evidence.evidence_validator import validate_evidence
from app.geospatial.image_alignment import align_pair
from app.geospatial.preprocessing import preprocess_optical, preprocess_sar, to_rgb
from app.geospatial.raster_loader import RasterData, open_raster
from app.models.change_detection.inference import change_statistics
from app.models.optical_sar.inference import compare_modalities
from app.models.registry import get_registry
from app.services import storage_service

logger = get_logger(__name__)


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def load_image(db: Session, image_id: str) -> models.SatelliteImage:
    image = db.get(models.SatelliteImage, image_id)
    if image is None:
        image = db.query(models.SatelliteImage).filter(
            models.SatelliteImage.filename == image_id
        ).first()
    if image is None:
        raise NotFoundError(f"Image '{image_id}' not found.")
    if not image.storage_path or not Path(image.storage_path).exists():
        raise NotFoundError(f"Image '{image_id}' has no stored file on disk.")
    return image


def _load_raster(image: models.SatelliteImage) -> RasterData:
    return open_raster(image.storage_path)


def _rgb_uint8(raster: RasterData) -> np.ndarray:
    result = to_rgb(raster)
    return result.array.astype(np.uint8)


def _analysis_stem(task: str, image_ids: list[str]) -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S")
    short = "_".join(i[:6] for i in image_ids)
    return f"{task.lower()}_{short}_{stamp}"


def _persist(db: Session, *, task: str, query: str, image_ids: list[str],
             trace: ExecutionTrace, result: AnalysisResult, user_id: str | None,
             started: float, status: str) -> models.Analysis:
    duration_ms = int((time.perf_counter() - started) * 1000)
    analysis = models.Analysis(
        user_id=user_id,
        query=query,
        task_type=task,
        status=status,
        input_image_ids=image_ids,
        selected_models=trace.selected_models,
        result=result.model_dump(mode="json", exclude={"trace"}),
        confidence=result.confidence,
        warnings=result.warnings,
        errors=result.errors,
        processing_duration_ms=duration_ms,
        execution_id=trace.execution_id,
        completed_at=dt.datetime.now(dt.timezone.utc) if status != "RUNNING" else None,
    )
    db.add(analysis)
    db.flush()

    trace_row = models.ExecutionTrace(
        analysis_id=analysis.id,
        execution_steps=[s.to_dict() for s in trace.steps],
        model_versions=trace.model_versions,
        execution_duration_ms=int(trace.duration_ms),
        warnings=trace.warnings,
        errors=trace.errors,
    )
    db.add(trace_row)
    db.flush()

    result.analysis_id = analysis.id
    result.processing_duration_ms = duration_ms
    # Commit here: the direct analysis routes return the service result without
    # committing, so the analysis + trace would otherwise be discarded when the
    # request-scoped session closes.
    db.commit()
    return analysis


def _unavailable_result(task: str, trace: ExecutionTrace, reason: str,
                        warnings: list[str] | None = None) -> AnalysisResult:
    return integrate(
        task=task, trace_dict=trace.finalize("UNAVAILABLE").to_dict(),
        model_outputs=[], answer=None, status="UNAVAILABLE",
        warnings=(warnings or []) + [reason],
        confidence=None, confidence_basis="model unavailable",
    )


def _failed_result(task: str, trace: ExecutionTrace, error: str,
                   warnings: list[str] | None = None) -> AnalysisResult:
    """Structured result for a genuine execution failure (not a missing model).

    ``UNAVAILABLE`` is reserved for models/checkpoints that are not installed;
    an invalid input (e.g. non-overlapping geometry, modality mismatch) or an
    inference error is a ``FAILED`` run and is surfaced as such.
    """
    return integrate(
        task=task, trace_dict=trace.finalize("FAILED").to_dict(),
        model_outputs=[], answer=None, status="FAILED",
        warnings=warnings or [], errors=[error],
        confidence=None, confidence_basis="execution failed",
    )


# --------------------------------------------------------------------------- #
# Single-image workflows
# --------------------------------------------------------------------------- #

def run_vqa(db: Session, image_id: str, question: str,
            user_id: str | None = None) -> AnalysisResult:
    started = time.perf_counter()
    trace = ExecutionTrace("SINGLE_IMAGE_VQA")
    image = load_image(db, image_id)
    trace.add_model("GeoChat-VLM", "1.0-remote-sensing")

    trace.begin("metadata_validator")
    if image.modality == "SAR":
        trace.complete("metadata_validator", "SAR image detected")
        trace.skip("remote_sensing_vqa", "VQA model supports optical/multispectral only")
        result = _unavailable_result(
            "SINGLE_IMAGE_VQA", trace,
            "VQA is not supported for SAR-only input by the registered model.",
        )
        _persist(db, task="SINGLE_IMAGE_VQA", query=question, image_ids=[image.id],
                 trace=trace, result=result, user_id=user_id, started=started,
                 status="UNAVAILABLE")
        return result
    trace.complete("metadata_validator", f"{image.modality} image, {image.width}x{image.height}")

    trace.begin("image_preprocessor")
    raster = _load_raster(image)
    rgb = _rgb_uint8(raster)
    trace.complete("image_preprocessor", "RGB composite prepared")

    registry = get_registry()
    model = registry.get("GeoChat-VLM")
    trace.begin("remote_sensing_vqa")
    if model is None or not model.is_available():
        reason = model.load_error if model else "model not registered"
        trace.mark_unavailable("remote_sensing_vqa", reason or "unavailable")
        result = _unavailable_result(
            "SINGLE_IMAGE_VQA", trace,
            f"Remote-sensing VQA model is unavailable: {reason}. "
            "Provide the checkpoint (see scripts/download_models.py) to enable VQA.",
        )
        _persist(db, task="SINGLE_IMAGE_VQA", query=question, image_ids=[image.id],
                 trace=trace, result=result, user_id=user_id, started=started,
                 status="UNAVAILABLE")
        return result

    output = model.predict({"image": rgb, "question": question})
    trace.complete("remote_sensing_vqa", f"{output.inference_ms} ms", warnings=output.warnings)

    trace.begin("evidence_validator")
    report = validate_evidence(output)
    trace.complete("evidence_validator", "output structure checked", warnings=report.warnings)

    confidence, basis = confidence_from_output(output)
    result = integrate(
        task="SINGLE_IMAGE_VQA", trace_dict=trace.finalize("COMPLETED").to_dict(),
        model_outputs=[output], query=question,
        answer=(output.data or {}).get("answer"),
        evidence=output.evidence, data=output.data,
        confidence=confidence, confidence_basis=basis,
        warnings=report.warnings, status="COMPLETED",
    )
    _persist(db, task="SINGLE_IMAGE_VQA", query=question, image_ids=[image.id],
             trace=trace, result=result, user_id=user_id, started=started, status="COMPLETED")
    return result


def run_caption(db: Session, image_id: str, detailed: bool = True,
                user_id: str | None = None) -> AnalysisResult:
    started = time.perf_counter()
    trace = ExecutionTrace("IMAGE_CAPTIONING")
    image = load_image(db, image_id)
    trace.add_model("RS-Captioner", "0.9-lora")

    trace.begin("metadata_validator")
    if image.modality == "SAR":
        trace.complete("metadata_validator", "SAR image detected")
        trace.skip("rs_captioner", "captioning model supports optical/multispectral only")
        result = _unavailable_result(
            "IMAGE_CAPTIONING", trace,
            "Captioning is not supported for SAR-only input by the registered model.",
        )
        _persist(db, task="IMAGE_CAPTIONING", query="caption", image_ids=[image.id],
                 trace=trace, result=result, user_id=user_id, started=started,
                 status="UNAVAILABLE")
        return result
    trace.complete("metadata_validator", f"{image.modality} image")

    trace.begin("image_preprocessor")
    rgb = _rgb_uint8(_load_raster(image))
    trace.complete("image_preprocessor", "RGB composite prepared")

    registry = get_registry()
    model = registry.get("RS-Captioner")
    trace.begin("rs_captioner")
    if model is None or not model.is_available():
        reason = model.load_error if model else "model not registered"
        trace.mark_unavailable("rs_captioner", reason or "unavailable")
        result = _unavailable_result(
            "IMAGE_CAPTIONING", trace,
            f"Captioning model is unavailable: {reason}.",
        )
        _persist(db, task="IMAGE_CAPTIONING", query="caption", image_ids=[image.id],
                 trace=trace, result=result, user_id=user_id, started=started,
                 status="UNAVAILABLE")
        return result

    output = model.predict({"image": rgb, "detailed": detailed})
    trace.complete("rs_captioner", f"{output.inference_ms} ms", warnings=output.warnings)

    trace.begin("evidence_validator")
    report = validate_evidence(output)
    trace.complete("evidence_validator", "caption structure checked", warnings=report.warnings)

    confidence, basis = confidence_from_output(output)
    result = integrate(
        task="IMAGE_CAPTIONING", trace_dict=trace.finalize("COMPLETED").to_dict(),
        model_outputs=[output], query="caption",
        answer=(output.data or {}).get("caption"),
        evidence=output.evidence, data=output.data,
        confidence=confidence, confidence_basis=basis,
        warnings=report.warnings, status="COMPLETED",
    )
    _persist(db, task="IMAGE_CAPTIONING", query="caption", image_ids=[image.id],
             trace=trace, result=result, user_id=user_id, started=started, status="COMPLETED")
    return result


def run_grounding(db: Session, image_id: str, query: str,
                  user_id: str | None = None) -> AnalysisResult:
    started = time.perf_counter()
    trace = ExecutionTrace("TEXT_GROUNDED_DETECTION")
    image = load_image(db, image_id)
    trace.add_model("GeoChat-Grounding", "1.0-grounding")

    trace.begin("query_analyzer")
    trace.complete("query_analyzer", f"object phrase: '{query}'")

    trace.begin("image_preprocessor")
    raster = _load_raster(image)
    rgb = _rgb_uint8(raster)
    trace.complete("image_preprocessor", "RGB composite prepared")

    registry = get_registry()
    model = registry.get("GeoChat-Grounding")
    trace.begin("geochat_grounding")
    if model is None or not model.is_available():
        reason = model.load_error if model else "model not registered"
        trace.mark_unavailable("geochat_grounding", reason or "unavailable")
        result = _unavailable_result(
            "TEXT_GROUNDED_DETECTION", trace,
            f"Grounding model is unavailable: {reason}.",
        )
        _persist(db, task="TEXT_GROUNDED_DETECTION", query=query, image_ids=[image.id],
                 trace=trace, result=result, user_id=user_id, started=started,
                 status="UNAVAILABLE")
        return result

    output = model.predict({"image": rgb, "query": query,
                            "height": rgb.shape[0], "width": rgb.shape[1]})
    trace.complete("geochat_grounding", f"{output.inference_ms} ms", warnings=output.warnings)

    trace.begin("annotator")
    evidence = list(output.evidence)
    detections = (output.data or {}).get("detections", [])
    if detections:
        from app.evidence.bounding_box_visualizer import draw_boxes

        out_path = storage_service.results_path(
            f"{_analysis_stem('grounding', [image.id])}_boxes.png"
        )
        draw_boxes(rgb, detections, out_path)
        evidence.append({
            "kind": "image", "label": "Annotated detections",
            "detail": f"{len(detections)} region(s)", "artifact_path": str(out_path),
        })
        trace.complete("annotator", f"{len(detections)} box(es) rendered")
    else:
        trace.complete("annotator", "no detections to render")

    trace.begin("evidence_validator")
    report = validate_evidence(output)
    trace.complete("evidence_validator", "boxes validated", warnings=report.warnings)

    confidence, basis = confidence_from_output(output)
    result = integrate(
        task="TEXT_GROUNDED_DETECTION", trace_dict=trace.finalize("COMPLETED").to_dict(),
        model_outputs=[output], query=query,
        answer=_grounding_answer(query, detections, output),
        evidence=evidence, data=output.data,
        confidence=confidence, confidence_basis=basis,
        warnings=report.warnings, status="COMPLETED",
    )
    _persist(db, task="TEXT_GROUNDED_DETECTION", query=query, image_ids=[image.id],
             trace=trace, result=result, user_id=user_id, started=started, status="COMPLETED")
    return result


def _grounding_answer(query: str, detections: list[dict[str, Any]], output: Any) -> str:
    if (output.data or {}).get("not_found"):
        return f"No instance of '{query}' was found in the image by the model."
    if not detections:
        return f"The model produced no localisable regions for '{query}'."
    return f"Located {len(detections)} instance(s) of '{query}' (pixel-space bounding boxes)."


# --------------------------------------------------------------------------- #
# Bi-temporal change detection
# --------------------------------------------------------------------------- #

def run_change_detection(db: Session, image_id_a: str, image_id_b: str,
                         threshold: float = 0.75, *, classify_semantics: bool = False,
                         model_name: str = "Siamese-U-Net",
                         user_id: str | None = None) -> AnalysisResult:
    started = time.perf_counter()
    trace = ExecutionTrace("BI_TEMPORAL_CHANGE")
    image_a = load_image(db, image_id_a)
    image_b = load_image(db, image_id_b)
    registry = get_registry()
    model = registry.get(model_name)
    model_version = model.metadata.version if model else "unknown"
    step_name = "changeformer" if model_name == "ChangeFormer" else "siamese_unet"
    trace.add_model(model_name, model_version)

    trace.begin("pair_validator")
    raster_a = _load_raster(image_a)
    raster_b = _load_raster(image_b)
    try:
        alignment = align_pair(raster_a, raster_b)
    except IncompatibleImagesError as exc:
        trace.fail("pair_validator", str(exc))
        result = _failed_result("BI_TEMPORAL_CHANGE", trace, str(exc))
        _persist(db, task="BI_TEMPORAL_CHANGE", query="change detection",
                 image_ids=[image_a.id, image_b.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="FAILED")
        return result
    if not alignment.compatible:
        detail = "; ".join(alignment.errors) or "images incompatible"
        trace.fail("pair_validator", detail)
        result = _failed_result(
            "BI_TEMPORAL_CHANGE", trace,
            "Images are not geometrically compatible: " + detail,
        )
        _persist(db, task="BI_TEMPORAL_CHANGE", query="change detection",
                 image_ids=[image_a.id, image_b.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="FAILED")
        return result
    trace.complete("pair_validator",
                   f"overlap {alignment.overlap_fraction * 100:.1f}%",
                   warnings=alignment.warnings)

    trace.begin("image_alignment")
    aligned_a = alignment.raster_a
    aligned_b = alignment.raster_b
    proc_a = preprocess_optical(aligned_a, normalize=True)
    proc_b = preprocess_optical(aligned_b, normalize=True)
    trace.complete("image_alignment", " -> ".join(alignment.steps))

    trace.begin(step_name)
    if model is None or not model.is_available():
        reason = model.load_error if model else "model not registered"
        trace.mark_unavailable(step_name, reason or "unavailable")
        result = _unavailable_result(
            "BI_TEMPORAL_CHANGE", trace,
            f"{model_name} is unavailable: {reason or 'model not registered'}.",
        )
        _persist(db, task="BI_TEMPORAL_CHANGE", query="change detection",
                 image_ids=[image_a.id, image_b.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="UNAVAILABLE")
        return result

    output = model.predict({"image_a": proc_a.array, "image_b": proc_b.array,
                            "threshold": threshold})
    if output.status != "COMPLETED":
        detail = "; ".join(output.errors) or "inference failed"
        trace.fail(step_name, detail)
        result = _failed_result("BI_TEMPORAL_CHANGE", trace, detail)
        _persist(db, task="BI_TEMPORAL_CHANGE", query="change detection",
                 image_ids=[image_a.id, image_b.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="FAILED")
        return result
    trace.complete(step_name, f"{output.inference_ms} ms", warnings=output.warnings)

    prob_map = output.data["probability_map"]
    mask = output.data["change_mask"]
    resolution = image_a.resolution or image_b.resolution
    stats = change_statistics(prob_map, mask, resolution)

    trace.begin("change_map_generator")
    rgb_before = _rgb_uint8(aligned_a)
    artifacts = save_change_artifacts(
        prob_map, mask, rgb_before, settings.RESULTS_DIR,
        _analysis_stem("change", [image_a.id, image_b.id]),
    )
    trace.complete("change_map_generator", "heatmap + overlay written")

    trace.begin("evidence_validator")
    report = validate_evidence(output, expected_shape=prob_map.shape[-2:])
    trace.complete("evidence_validator", "change map validated", warnings=report.warnings)

    # The Siamese U-Net exposes a per-pixel probability map and deliberately
    # reports no aggregate scalar (it would not be a calibrated confidence), so
    # we pass the model's own confidence/basis through unchanged.
    confidence, basis = confidence_from_output(output)

    evidence = [{
        "kind": "change_map", "label": "Change mask",
        "detail": f"{stats['change_fraction_of_valid'] * 100:.2f}% of valid pixels changed "
                  f"(threshold {threshold})",
        "value": {k: v for k, v in stats.items() if not isinstance(v, np.ndarray)},
    }]
    for name, path in artifacts.items():
        evidence.append({"kind": "image", "label": name.replace("_", " ").title(),
                         "detail": "visual evidence", "artifact_path": path})

    answer = (
        f"{'Change' if stats['changed_pixels'] else 'No change'} detected between the two "
        f"observations at threshold {threshold}. "
        f"{stats['change_fraction_of_valid'] * 100:.2f}% of valid pixels changed"
        + (f" (~{stats['changed_area_hectares']:.2f} ha)." if stats.get("changed_area_hectares") else ".")
    )
    if classify_semantics:
        answer += " Semantic land-cover transitions were requested but are not produced."

    data = {k: v for k, v in output.data.items()
            if k not in {"probability_map", "change_mask"}}
    data["statistics"] = stats
    data["alignment"] = alignment.to_dict()

    result = integrate(
        task="BI_TEMPORAL_CHANGE", trace_dict=trace.finalize("COMPLETED").to_dict(),
        model_outputs=[output], query="change detection", answer=answer,
        evidence=evidence, data=data, confidence=confidence, confidence_basis=basis,
        warnings=report.warnings, status="COMPLETED",
    )
    _persist(db, task="BI_TEMPORAL_CHANGE", query="change detection",
             image_ids=[image_a.id, image_b.id], trace=trace, result=result,
             user_id=user_id, started=started, status="COMPLETED")
    return result


# --------------------------------------------------------------------------- #
# Optical-SAR fusion
# --------------------------------------------------------------------------- #

def run_optical_sar(db: Session, optical_image_id: str, sar_image_id: str,
                    task: str = "LAND_COVER", user_id: str | None = None) -> AnalysisResult:
    started = time.perf_counter()
    trace = ExecutionTrace("OPTICAL_SAR_FUSION")
    optical_image = load_image(db, optical_image_id)
    sar_image = load_image(db, sar_image_id)
    trace.add_model("DualEncoder-FusionNet", "0.6-fusion")

    trace.begin("modality_checker")
    if optical_image.modality not in {"OPTICAL", "MULTISPECTRAL"} or sar_image.modality != "SAR":
        detail = (f"modality mismatch: expected optical+SAR, got "
                  f"{optical_image.modality}+{sar_image.modality}")
        trace.fail("modality_checker", detail)
        result = _failed_result("OPTICAL_SAR_FUSION", trace, detail)
        _persist(db, task="OPTICAL_SAR_FUSION", query=task,
                 image_ids=[optical_image.id, sar_image.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="FAILED")
        return result
    trace.complete("modality_checker", "OPTICAL + SAR confirmed")

    trace.begin("dual_preprocessor")
    try:
        alignment = align_pair(_load_raster(optical_image), _load_raster(sar_image))
    except IncompatibleImagesError as exc:
        trace.fail("dual_preprocessor", str(exc))
        result = _failed_result("OPTICAL_SAR_FUSION", trace, str(exc))
        _persist(db, task="OPTICAL_SAR_FUSION", query=task,
                 image_ids=[optical_image.id, sar_image.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="FAILED")
        return result
    if not alignment.compatible:
        detail = "; ".join(alignment.errors) or "images incompatible"
        trace.fail("dual_preprocessor", detail)
        result = _failed_result(
            "OPTICAL_SAR_FUSION", trace,
            "Images not co-registrable: " + detail,
        )
        _persist(db, task="OPTICAL_SAR_FUSION", query=task,
                 image_ids=[optical_image.id, sar_image.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="FAILED")
        return result
    proc_optical = preprocess_optical(alignment.raster_a, normalize=True)
    proc_sar = preprocess_sar(alignment.raster_b, normalize=True)
    trace.complete("dual_preprocessor", "sensor-specific preprocessing applied",
                   warnings=alignment.warnings + proc_sar.warnings)

    registry = get_registry()
    model = registry.get("DualEncoder-FusionNet")
    trace.begin("fusion_network")
    if model is None or not model.is_available():
        reason = model.load_error if model else "model not registered"
        trace.mark_unavailable("fusion_network", reason or "unavailable")
        result = _unavailable_result(
            "OPTICAL_SAR_FUSION", trace,
            f"Fusion model is unavailable: {reason}. A trained fusion checkpoint is "
            "required; no simulated fusion result is produced.",
        )
        _persist(db, task="OPTICAL_SAR_FUSION", query=task,
                 image_ids=[optical_image.id, sar_image.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="UNAVAILABLE")
        return result

    output = model.predict({"optical": proc_optical.array, "sar": proc_sar.array})
    if output.status != "COMPLETED":
        detail = "; ".join(output.errors) or "inference failed"
        trace.fail("fusion_network", detail)
        result = _failed_result("OPTICAL_SAR_FUSION", trace, detail)
        _persist(db, task="OPTICAL_SAR_FUSION", query=task,
                 image_ids=[optical_image.id, sar_image.id], trace=trace, result=result,
                 user_id=user_id, started=started, status="FAILED")
        return result
    trace.complete("fusion_network", f"{output.inference_ms} ms", warnings=output.warnings)

    fused = output.data["fused_probability_map"]
    comparison = compare_modalities(fused, output.data["optical_probability_map"],
                                    output.data["sar_probability_map"])

    trace.begin("evidence_validator")
    report = validate_evidence(output, expected_shape=fused.shape[-2:])
    trace.complete("evidence_validator", "fusion output validated", warnings=report.warnings)

    confidence, basis = confidence_from_output(output)
    classes = output.data["classes"]
    fractions = output.data["class_fractions_fused"]
    dominant = max(fractions, key=fractions.get) if fractions else "n/a"

    evidence = list(output.evidence) + [{
        "kind": "metric", "label": "Fusion vs single-modality disagreement",
        "detail": f"optical {comparison['fusion_vs_optical_disagreement']:.3f} · "
                  f"sar {comparison['fusion_vs_sar_disagreement']:.3f}",
        "value": comparison,
    }]

    answer = (
        f"Joint optical-SAR fusion predicts '{dominant}' as the dominant surface class "
        f"({fractions.get(dominant, 0) * 100:.1f}% of pixels). The fused map is produced "
        "by the trained fusion head."
    )
    data = {k: v for k, v in output.data.items() if not isinstance(v, np.ndarray)}
    data["modality_comparison"] = comparison
    data["alignment"] = alignment.to_dict()

    result = integrate(
        task="OPTICAL_SAR_FUSION", trace_dict=trace.finalize("COMPLETED").to_dict(),
        model_outputs=[output], query=task, answer=answer, evidence=evidence, data=data,
        confidence=confidence, confidence_basis=basis, warnings=report.warnings,
        status="COMPLETED",
    )
    _persist(db, task="OPTICAL_SAR_FUSION", query=task,
             image_ids=[optical_image.id, sar_image.id], trace=trace, result=result,
             user_id=user_id, started=started, status="COMPLETED")
    return result
