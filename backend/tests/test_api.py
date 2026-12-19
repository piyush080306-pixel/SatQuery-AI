"""Cross-cutting API surface: auth, models, history, reports, errors."""
from __future__ import annotations


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #

def test_register_login_and_me(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={"username": "alice", "email": "alice@example.com", "password": "s3cret-pass"},
    )
    assert reg.status_code == 201, reg.text
    assert reg.json()["username"] == "alice"

    login = client.post(
        "/api/v1/auth/login", json={"username": "alice", "password": "s3cret-pass"}
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    assert token

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["authenticated"] is True
    assert me.json()["username"] == "alice"


def test_duplicate_registration_rejected(client):
    payload = {"username": "bob", "email": "bob@example.com", "password": "another-pass"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    dup = client.post("/api/v1/auth/register", json=payload)
    assert dup.status_code == 422
    assert dup.json()["error"]["code"] == "validation_error"


def test_login_with_wrong_password_rejected(client):
    client.post(
        "/api/v1/auth/register",
        json={"username": "carol", "email": "carol@example.com", "password": "good-pass-1"},
    )
    resp = client.post(
        "/api/v1/auth/login", json={"username": "carol", "password": "wrong-pass"}
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "authentication_error"


def test_anonymous_access_allowed_but_strict_rejects(client):
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["authenticated"] is False

    strict = client.get("/api/v1/auth/me/strict")
    assert strict.status_code == 401


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #

def test_list_models(client):
    resp = client.get("/api/v1/models")
    assert resp.status_code == 200
    names = {m["model_name"] for m in resp.json()}
    assert {"GeoChat-VLM", "Siamese-U-Net", "DualEncoder-FusionNet"} <= names


def test_model_status(client):
    resp = client.get("/api/v1/models/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] >= 6
    assert body["available"] + body["unavailable"] == body["total"]
    assert body["device"]["resolved_device"] in {"cpu", "cuda", "mps"}


def test_get_model_by_name(client):
    resp = client.get("/api/v1/models/Siamese-U-Net")
    assert resp.status_code == 200
    assert resp.json()["model_name"] == "Siamese-U-Net"


def test_get_unknown_model_returns_404(client):
    resp = client.get("/api/v1/models/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


# --------------------------------------------------------------------------- #
# History
# --------------------------------------------------------------------------- #

def test_history_empty_then_populated(client, optical_geotiff, store_image):
    empty = client.get("/api/v1/history")
    assert empty.status_code == 200
    assert empty.json()["total"] == 0

    image, _ = store_image(optical_geotiff("history_api.tif"))
    client.post("/api/v1/analyze/vqa", json={"image_id": image.id, "question": "what is this?"})

    listing = client.get("/api/v1/history")
    body = listing.json()
    assert body["total"] >= 1
    first = body["items"][0]

    single = client.get(f"/api/v1/history/{first['id']}")
    assert single.status_code == 200
    assert single.json()["id"] == first["id"]


def test_get_unknown_analysis_returns_404(client):
    resp = client.get("/api/v1/history/nonexistent")
    assert resp.status_code == 404


# --------------------------------------------------------------------------- #
# Reports
# --------------------------------------------------------------------------- #

def test_generate_and_download_json_report(client, optical_geotiff, store_image):
    image, _ = store_image(optical_geotiff("report.tif"))
    analysis = client.post(
        "/api/v1/analyze/vqa", json={"image_id": image.id, "question": "describe"}
    ).json()

    created = client.post(
        "/api/v1/reports/generate",
        json={"analysis_id": analysis["analysis_id"], "format": "JSON"},
    )
    assert created.status_code == 201, created.text
    report = created.json()
    assert report["report_format"] == "JSON"

    download = client.get(f"/api/v1/reports/{report['id']}")
    assert download.status_code == 200
    assert download.content

    listed = client.get("/api/v1/reports", params={"analysis_id": analysis["analysis_id"]})
    assert listed.status_code == 200
    assert any(r["id"] == report["id"] for r in listed.json())


def test_generate_report_for_unknown_analysis_returns_404(client):
    resp = client.post(
        "/api/v1/reports/generate", json={"analysis_id": "missing", "format": "JSON"}
    )
    assert resp.status_code == 404


# --------------------------------------------------------------------------- #
# Middleware / errors
# --------------------------------------------------------------------------- #

def test_request_id_header_present(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-request-id")


def test_unknown_route_returns_404(client):
    resp = client.get("/api/v1/definitely-not-a-route")
    assert resp.status_code == 404
