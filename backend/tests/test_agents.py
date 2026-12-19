"""Agentic controller: query analysis, task classification and execution."""
from __future__ import annotations

import pytest

from app.agents.input_analyzer import InputAnalysis
from app.agents.query_analyzer import analyze_query
from app.agents.task_classifier import classify_task


# --------------------------------------------------------------------------- #
# Unit-level: query analysis and task classification
# --------------------------------------------------------------------------- #

def test_query_analyzer_detects_change_intent():
    qa = analyze_query("What changed between these two images?")
    assert qa.task == "BI_TEMPORAL_CHANGE"
    assert qa.signals["asks_for_change"] is True


def test_query_analyzer_detects_grounding_and_objects():
    qa = analyze_query("locate the buildings in the image")
    assert qa.task == "TEXT_GROUNDED_DETECTION"
    assert any("building" in obj for obj in qa.referenced_objects)


def test_query_analyzer_detects_caption_intent():
    qa = analyze_query("describe the scene in this satellite image")
    assert qa.task == "IMAGE_CAPTIONING"


def test_classifier_routes_optical_sar_pair_to_fusion():
    query = analyze_query("analyse these images")
    inputs = InputAnalysis(
        image_count=2, image_ids=["a", "b"], modalities=["OPTICAL", "SAR"],
        has_optical=True, has_sar=True, is_optical_sar_pair=True,
    )
    classification = classify_task(query, inputs)
    assert classification.task == "OPTICAL_SAR_FUSION"


def test_classifier_routes_two_optical_images_to_change():
    query = analyze_query("what changed?")
    inputs = InputAnalysis(
        image_count=2, image_ids=["a", "b"], modalities=["OPTICAL", "OPTICAL"],
        has_optical=True, is_bitemporal_candidate=True,
    )
    classification = classify_task(query, inputs)
    assert classification.task == "BI_TEMPORAL_CHANGE"


def test_classifier_without_images_is_incompatible():
    query = analyze_query("what is in this image?")
    classification = classify_task(query, InputAnalysis(image_count=0))
    assert classification.compatible is False


# --------------------------------------------------------------------------- #
# End-to-end agent endpoint
# --------------------------------------------------------------------------- #

@pytest.mark.slow
def test_agent_change_detection_end_to_end(client, optical_geotiff, store_image,
                                           change_checkpoint):
    image_a, _ = store_image(optical_geotiff("agent_a.tif", seed=1))
    image_b, _ = store_image(optical_geotiff("agent_b.tif", seed=2))

    resp = client.post(
        "/api/v1/agent/query",
        json={"query": "What changed between these two images?", "image_ids": [image_a.id, image_b.id]},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["job"] is None
    result = body["result"]
    assert result["task"] == "BI_TEMPORAL_CHANGE"
    assert result["status"] == "COMPLETED"
    assert result["trace"]["selected_models"] == ["Siamese-U-Net"]
    assert result["trace"]["steps"]


def test_agent_no_images_returns_failed(client):
    resp = client.post("/api/v1/agent/query", json={"query": "what is here?", "image_ids": []})
    assert resp.status_code == 200, resp.text
    result = resp.json()["result"]
    assert result["status"] == "FAILED"
    assert result["errors"]


def test_agent_vqa_single_image(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("agent_vqa.tif"))
    resp = client.post(
        "/api/v1/agent/query",
        json={"query": "how many buildings are there?", "image_ids": [image.id]},
    )
    assert resp.status_code == 200, resp.text
    result = resp.json()["result"]
    assert result["task"] == "SINGLE_IMAGE_VQA"
    assert result["status"] in {"UNAVAILABLE", "COMPLETED", "FAILED"}


@pytest.mark.slow
def test_agent_optical_sar_fusion_end_to_end(client, optical_geotiff, sar_geotiff,
                                             store_image, fusion_checkpoint):
    optical, _ = store_image(optical_geotiff("agent_fus_optical.tif"))
    sar, _ = store_image(sar_geotiff("agent_fus_sar.tif"))
    resp = client.post(
        "/api/v1/agent/query",
        json={
            "query": "combine the optical and SAR imagery for land cover",
            "image_ids": [optical.id, sar.id],
        },
    )
    assert resp.status_code == 200, resp.text
    result = resp.json()["result"]
    assert result["task"] == "OPTICAL_SAR_FUSION"
    assert result["status"] == "COMPLETED"


def test_agent_execution_trace_endpoint(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("agent_trace.tif"))
    result = client.post(
        "/api/v1/agent/query",
        json={"query": "how many buildings?", "image_ids": [image.id]},
    ).json()["result"]
    execution_id = result["execution_id"]
    assert execution_id

    status = client.get(f"/api/v1/executions/{execution_id}")
    assert status.status_code == 200
    assert status.json()["execution_id"] == execution_id

    trace = client.get(f"/api/v1/executions/{execution_id}/trace")
    assert trace.status_code == 200
    assert trace.json()["execution_id"] == execution_id
