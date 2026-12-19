"""Single-image visual question answering workflow.

Without a downloaded remote-sensing VLM the VQA model legitimately reports
UNAVAILABLE. These tests assert that honest behaviour (and never a fabricated
answer).
"""
from __future__ import annotations

from app.models.registry import get_registry


def _vqa(client, image_id, question="What is the dominant land cover?"):
    return client.post(
        "/api/v1/analyze/vqa", json={"image_id": image_id, "question": question}
    )


def test_vqa_optical(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("vqa_optical.tif"))
    resp = _vqa(client, image.id)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["task"] == "SINGLE_IMAGE_VQA"
    assert body["analysis_id"]

    model = get_registry().get("GeoChat-VLM")
    assert model is not None
    if not model.is_available():
        assert body["status"] == "UNAVAILABLE"
        assert body["confidence"] is None
        assert body["answer"] is None
        steps = {s["tool"]: s["status"] for s in body["trace"]["steps"]}
        assert steps.get("remote_sensing_vqa") == "UNAVAILABLE"
    else:
        # If a checkpoint is genuinely present the model must have produced an answer.
        assert body["status"] in {"COMPLETED", "FAILED"}
        if body["status"] == "COMPLETED":
            assert body["answer"]


def test_vqa_on_sar_is_unsupported(client, sar_geotiff, store_image):
    image, _ = store_image(sar_geotiff("vqa_sar.tif"))
    resp = _vqa(client, image.id)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "UNAVAILABLE"
    assert any("sar" in w.lower() for w in body["warnings"])


def test_vqa_unknown_image_returns_404(client):
    resp = _vqa(client, "does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_vqa_rejects_empty_question(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("vqa_empty.tif"))
    resp = client.post(
        "/api/v1/analyze/vqa", json={"image_id": image.id, "question": ""}
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "request_validation_error"


def test_vqa_persists_history(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("vqa_history.tif"))
    result = _vqa(client, image.id).json()
    history = client.get("/api/v1/history", params={"task_type": "SINGLE_IMAGE_VQA"})
    assert history.status_code == 200
    body = history.json()
    assert body["total"] >= 1
    assert any(item["id"] == result["analysis_id"] for item in body["items"])
