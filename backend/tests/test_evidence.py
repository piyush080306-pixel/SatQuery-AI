"""Evidence validation, confidence handling, artifact rendering and reports."""
from __future__ import annotations

import numpy as np
import pytest

from app.evidence.change_map_generator import change_overlay, probability_heatmap
from app.evidence.confidence_estimator import (
    aggregate_confidence,
    confidence_from_output,
    confidence_from_probability_map,
)
from app.evidence.evidence_validator import validate_evidence
from app.models.base_model import ModelOutput
from app.reports.report_templates import build_report_context, context_to_markdown


# --------------------------------------------------------------------------- #
# Confidence handling
# --------------------------------------------------------------------------- #

def _output(**kwargs) -> ModelOutput:
    base = dict(model_name="m", model_version="1", task="SINGLE_IMAGE_VQA", status="COMPLETED")
    base.update(kwargs)
    return ModelOutput(**base)


def test_confidence_none_when_model_exposes_none():
    value, basis = confidence_from_output(_output(confidence=None))
    assert value is None
    assert basis


def test_confidence_passthrough_when_valid():
    value, basis = confidence_from_output(_output(confidence=0.82, confidence_basis="softmax"))
    assert value == pytest.approx(0.82)
    assert basis == "softmax"


def test_confidence_out_of_range_is_rejected():
    value, basis = confidence_from_output(_output(confidence=1.7))
    assert value is None
    assert "out-of-range" in basis.lower()


def test_confidence_from_probability_map():
    confident = np.zeros((10, 10), dtype=np.float32)  # far from threshold 0.5
    value, basis = confidence_from_probability_map(confident, 0.5)
    assert value == pytest.approx(1.0)
    assert basis

    ambiguous = np.full((10, 10), 0.5, dtype=np.float32)
    value2, _ = confidence_from_probability_map(ambiguous, 0.5)
    assert value2 == pytest.approx(0.0)


def test_aggregate_confidence_all_none():
    value, basis = aggregate_confidence([(None, "a"), (None, "b")])
    assert value is None
    assert "a" in basis


def test_aggregate_confidence_means_available_values():
    value, _ = aggregate_confidence([(0.4, "x"), (0.6, "y")])
    assert value == pytest.approx(0.5)


# --------------------------------------------------------------------------- #
# Evidence validation
# --------------------------------------------------------------------------- #

def test_validate_evidence_valid_output():
    output = _output(task="BI_TEMPORAL_CHANGE", data={
        "probability_map": np.zeros((4, 4), dtype=np.float32),
        "change_mask": np.zeros((4, 4), dtype=np.uint8),
    }, evidence=[{"kind": "change_map", "label": "x"}])
    report = validate_evidence(output, expected_shape=(4, 4))
    assert report.valid is True
    assert report.checks["executed"] is True


def test_validate_evidence_missing_expected_fields():
    output = _output(task="BI_TEMPORAL_CHANGE", data={"probability_map": np.zeros((4, 4))})
    report = validate_evidence(output)
    assert report.valid is False
    assert report.errors


def test_validate_evidence_non_completed_output():
    output = _output(status="FAILED", errors=["boom"])
    report = validate_evidence(output)
    assert report.valid is False
    assert report.checks["executed"] is False


def test_validate_evidence_shape_mismatch_warns():
    output = _output(task="BI_TEMPORAL_CHANGE", data={
        "probability_map": np.zeros((8, 8), dtype=np.float32),
        "change_mask": np.zeros((8, 8), dtype=np.uint8),
    }, evidence=[{"kind": "change_map", "label": "x"}])
    report = validate_evidence(output, expected_shape=(4, 4))
    assert report.valid is True
    assert any("shape" in w for w in report.warnings)


# --------------------------------------------------------------------------- #
# Artifact rendering
# --------------------------------------------------------------------------- #

def test_probability_heatmap_shape_and_dtype():
    heat = probability_heatmap(np.linspace(0, 1, 64).reshape(8, 8))
    assert heat.shape == (8, 8, 3)
    assert heat.dtype == np.uint8


def test_change_overlay_shape():
    image = (np.random.default_rng(0).random((16, 16, 3)) * 255).astype(np.uint8)
    mask = np.zeros((16, 16), dtype=np.uint8)
    mask[4:8, 4:8] = 1
    overlay = change_overlay(image, mask)
    assert overlay.shape == image.shape
    assert overlay.dtype == np.uint8


# --------------------------------------------------------------------------- #
# Report context
# --------------------------------------------------------------------------- #

def test_build_report_context_and_markdown():
    ctx = build_report_context(
        analysis={
            "id": "a1", "execution_id": "e1", "query": "what changed?",
            "task_type": "BI_TEMPORAL_CHANGE", "status": "COMPLETED",
            "result": {"answer": "change detected", "evidence": [], "warnings": []},
            "confidence": None, "warnings": [], "errors": [],
            "selected_models": ["Siamese-U-Net"],
        },
        images=[{"filename": "a.tif", "modality": "OPTICAL", "width": 8, "height": 8,
                 "band_count": 3, "crs": "EPSG:32633", "resolution": 10,
                 "acquisition_date": None}],
        trace=None,
    )
    assert ctx["brand"] == "SatQuery AI"
    assert ctx["answer"] == "change detected"
    assert ctx["model_limitations"]
    markdown = context_to_markdown(ctx)
    assert "SatQuery AI" in markdown
    assert "change detected" in markdown
