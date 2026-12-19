"""Bi-temporal change detection workflow (real Siamese U-Net inference)."""
from __future__ import annotations

import pytest

from app.models.registry import get_registry


def _change(client, a_id, b_id, **extra):
    payload = {"image_id_a": a_id, "image_id_b": b_id, **extra}
    return client.post("/api/v1/analyze/change-detection", json=payload)


@pytest.mark.slow
def test_change_detection_completed(client, optical_geotiff, store_image, change_checkpoint):
    image_a, _ = store_image(optical_geotiff("cd_a.tif", seed=1))
    image_b, _ = store_image(optical_geotiff("cd_b.tif", seed=2))

    model = get_registry().get("Siamese-U-Net")
    assert model is not None and model.is_available(), "dev checkpoint should be available"
    assert model.metadata.provenance["quality_status"] == "EXPERIMENTAL_SYNTHETIC"
    model_info = client.get("/api/v1/models").json()
    siamese_info = next(item for item in model_info if item["model_name"] == "Siamese-U-Net")
    assert siamese_info["provenance"]["quality_status"] == "EXPERIMENTAL_SYNTHETIC"

    resp = _change(client, image_a.id, image_b.id, threshold=0.5)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["task"] == "BI_TEMPORAL_CHANGE"
    assert body["status"] == "COMPLETED"
    # Pixel-level model: aggregate confidence is intentionally null.
    assert body["confidence"] is None
    assert body["confidence_basis"]

    stats = body["data"]["statistics"]
    assert "change_fraction_of_valid" in stats
    assert stats["valid_pixels"] > 0

    kinds = {e["kind"] for e in body["evidence"]}
    assert "change_map" in kinds
    assert any(e.get("artifact_path") for e in body["evidence"])


@pytest.mark.slow
def test_change_detection_threshold_changes_mask(client, optical_geotiff, store_image,
                                                 change_checkpoint):
    image_a, _ = store_image(optical_geotiff("cd_t_a.tif", seed=3))
    image_b, _ = store_image(optical_geotiff("cd_t_b.tif", seed=4))

    low = _change(client, image_a.id, image_b.id, threshold=0.1).json()
    high = _change(client, image_a.id, image_b.id, threshold=0.9).json()
    assert low["data"]["statistics"]["changed_pixels"] >= high["data"]["statistics"]["changed_pixels"]


@pytest.mark.slow
def test_change_detection_rejects_incompatible_geometry(client, optical_geotiff, store_image,
                                                        change_checkpoint):
    from rasterio.transform import from_origin

    image_a, _ = store_image(optical_geotiff("cd_far_a.tif", seed=5))
    far_b = optical_geotiff(
        "cd_far_b.tif", seed=6, transform=tuple(from_origin(9_000_000, 9_000_000, 10, 10))
    )
    image_b, _ = store_image(far_b)

    resp = _change(client, image_a.id, image_b.id)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] in {"FAILED", "UNAVAILABLE"}
    assert body["errors"]


def test_change_detection_unknown_image_returns_404(client):
    resp = _change(client, "nope-a", "nope-b")
    assert resp.status_code == 404


def test_change_detection_validation_bounds(client, optical_geotiff, store_image):
    image_a, _ = store_image(optical_geotiff("cd_val_a.tif"))
    resp = _change(client, image_a.id, image_a.id, threshold=2.0)
    assert resp.status_code == 422


def test_change_detection_can_select_unavailable_changeformer(
    client, optical_geotiff, store_image
):
    image_a, _ = store_image(optical_geotiff("cf_a.tif", seed=1))
    image_b, _ = store_image(optical_geotiff("cf_b.tif", seed=2))

    resp = _change(client, image_a.id, image_b.id, model_name="ChangeFormer")

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "UNAVAILABLE"
    assert body["selected_models"] == ["ChangeFormer"]
    steps = {step["tool"]: step["status"] for step in body["trace"]["steps"]}
    assert steps["changeformer"] == "UNAVAILABLE"


def test_change_detection_rejects_unknown_model_name(
    client, optical_geotiff, store_image
):
    image, _ = store_image(optical_geotiff("cd_unknown_model.tif"))
    resp = _change(client, image.id, image.id, model_name="Unknown")

    assert resp.status_code == 422
