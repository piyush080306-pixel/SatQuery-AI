"""Optical-SAR cross-modal fusion workflow (real dual-encoder inference)."""
from __future__ import annotations

import pytest

from app.models.registry import get_registry


def _fusion(client, optical_id, sar_id, task="LAND_COVER"):
    return client.post(
        "/api/v1/analyze/optical-sar",
        json={"optical_image_id": optical_id, "sar_image_id": sar_id, "task": task},
    )


@pytest.mark.slow
def test_optical_sar_fusion_completed(client, optical_geotiff, sar_geotiff, store_image,
                                      fusion_checkpoint):
    optical, _ = store_image(optical_geotiff("fus_optical.tif"))
    sar, _ = store_image(sar_geotiff("fus_sar.tif"))
    assert optical.modality in {"OPTICAL", "MULTISPECTRAL"}
    assert sar.modality == "SAR"

    model = get_registry().get("DualEncoder-FusionNet")
    assert model is not None and model.is_available(), "dev fusion checkpoint should be available"
    assert model.metadata.provenance["quality_status"] == "EXPERIMENTAL_SYNTHETIC"

    resp = _fusion(client, optical.id, sar.id)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["task"] == "OPTICAL_SAR_FUSION"
    assert body["status"] == "COMPLETED"
    assert isinstance(body["confidence"], float)
    assert 0.0 <= body["confidence"] <= 1.0

    classes = body["data"]["classes"]
    assert classes
    fractions = body["data"]["class_fractions_fused"]
    assert set(fractions) == set(classes)
    assert abs(sum(fractions.values()) - 1.0) < 0.01
    assert "modality_comparison" in body["data"]


@pytest.mark.slow
def test_optical_sar_fusion_rejects_modality_mismatch(client, optical_geotiff, store_image,
                                                      fusion_checkpoint):
    optical_a, _ = store_image(optical_geotiff("fus_mismatch_a.tif", seed=1))
    optical_b, _ = store_image(optical_geotiff("fus_mismatch_b.tif", seed=2))
    resp = _fusion(client, optical_a.id, optical_b.id)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "FAILED"
    assert any("modality" in e.lower() for e in body["errors"])


def test_optical_sar_unknown_image_returns_404(client):
    resp = _fusion(client, "no-optical", "no-sar")
    assert resp.status_code == 404
