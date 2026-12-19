"""Text-guided grounding workflow (VLM-backed)."""
from __future__ import annotations

from app.models.registry import get_registry
from app.models.grounding.inference import parse_grounding_output


def _ground(client, image_id, query="locate the buildings"):
    return client.post(
        "/api/v1/analyze/grounding", json={"image_id": image_id, "query": query}
    )


def test_grounding_optical(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("ground_optical.tif"))
    resp = _ground(client, image.id)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["task"] == "TEXT_GROUNDED_DETECTION"

    model = get_registry().get("GeoChat-Grounding")
    assert model is not None
    if not model.is_available():
        assert body["status"] == "UNAVAILABLE"
        steps = {s["tool"]: s["status"] for s in body["trace"]["steps"]}
        assert steps.get("geochat_grounding") == "UNAVAILABLE"
    else:
        assert body["status"] in {"COMPLETED", "FAILED"}


def test_grounding_unknown_image_returns_404(client):
    resp = _ground(client, "missing-image")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_grounding_rejects_empty_query(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("ground_empty.tif"))
    resp = client.post(
        "/api/v1/analyze/grounding", json={"image_id": image.id, "query": ""}
    )
    assert resp.status_code == 422


def test_grounding_parser_clips_out_of_bounds_boxes():
    detections, not_found = parse_grounding_output(
        '[{"label":"building","bbox":[-5,10,120,80]}]', width=100, height=60
    )

    assert not not_found
    assert detections[0]["box"] == {
        "x_min": 0.0,
        "y_min": 10.0,
        "x_max": 100.0,
        "y_max": 60.0,
        "width": 100.0,
        "height": 50.0,
    }
