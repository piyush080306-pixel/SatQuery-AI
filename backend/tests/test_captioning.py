"""Image captioning workflow (VLM-backed)."""
from __future__ import annotations

from app.models.registry import get_registry


def _caption(client, image_id, detailed=True):
    return client.post(
        "/api/v1/analyze/caption",
        json={"image_id": image_id, "detailed": detailed},
    )


def test_caption_optical(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("caption_optical.tif"))
    resp = _caption(client, image.id)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["task"] == "IMAGE_CAPTIONING"

    model = get_registry().get("RS-Captioner")
    assert model is not None
    if not model.is_available():
        assert body["status"] == "UNAVAILABLE"
        assert body["answer"] is None
        steps = {s["tool"]: s["status"] for s in body["trace"]["steps"]}
        assert steps.get("rs_captioner") == "UNAVAILABLE"
    else:
        assert body["status"] in {"COMPLETED", "FAILED"}
        if body["status"] == "COMPLETED":
            assert body["answer"]


def test_caption_on_sar_is_unsupported(client, sar_geotiff, store_image):
    image, _ = store_image(sar_geotiff("caption_sar.tif"))
    resp = _caption(client, image.id)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "UNAVAILABLE"
    assert any("sar" in w.lower() for w in body["warnings"])


def test_caption_unknown_image_returns_404(client):
    resp = _caption(client, "no-such-image")
    assert resp.status_code == 404
