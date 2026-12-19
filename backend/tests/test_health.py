"""Health, readiness and OpenAPI surface tests."""
from __future__ import annotations


def test_root_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["api"] == "/api/v1"


def test_versioned_health(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in {"ok", "degraded"}
    assert body["app"]
    assert "database" in body and body["database"]["available"] is True
    assert "models" in body
    assert body["models"]["total"] >= 6


def test_openapi_schema_available(client):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    for expected in (
        "/api/v1/health",
        "/api/v1/images/upload",
        "/api/v1/analyze/vqa",
        "/api/v1/agent/query",
        "/api/v1/models",
        "/api/v1/history",
        "/api/v1/reports/generate",
    ):
        assert expected in paths


def test_model_status_endpoint(client):
    resp = client.get("/api/v1/models/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 6
    assert body["device"]["resolved_device"] in {"cpu", "cuda", "mps"}
    names = {m["model_name"] for m in body["models"]}
    assert {"GeoChat-VLM", "Siamese-U-Net", "DualEncoder-FusionNet"} <= names
