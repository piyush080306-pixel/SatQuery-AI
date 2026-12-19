"""Image upload, validation and lifecycle endpoints."""
from __future__ import annotations


def _upload(client, path, *, filename=None, data=None, content_type="image/tiff"):
    with open(path, "rb") as fh:
        payload = fh.read()
    return client.post(
        "/api/v1/images/upload",
        files={"file": (filename or path.name, payload, content_type)},
        data=data or {},
    )


def test_upload_optical_geotiff(client, optical_geotiff):
    resp = _upload(client, optical_geotiff("upload_optical.tif"))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["validation"]["valid"] is True
    assert body["validation"]["format"] == "GEOTIFF"
    assert body["validation"]["modality"] == "OPTICAL"
    assert body["validation"]["geospatial_metadata_available"] is True
    assert body["image"]["band_count"] == 3
    assert body["image"]["crs"]
    assert body["image"]["id"]


def test_upload_sar_geotiff(client, sar_geotiff):
    resp = _upload(client, sar_geotiff("upload_sar.tif"))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["validation"]["modality"] == "SAR"


def test_upload_explicit_modality_override(client, optical_geotiff):
    resp = _upload(
        client,
        optical_geotiff("upload_override.tif"),
        data={"modality": "MULTISPECTRAL"},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["validation"]["modality"] == "MULTISPECTRAL"


def test_upload_rejects_unsupported_format(client, tmp_root):
    path = tmp_root / "uploads" / "notes.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"just some text")
    resp = _upload(client, path)
    assert resp.status_code == 422, resp.text
    assert resp.json()["error"]["code"] == "unsupported_format"


def test_upload_rejects_corrupt_image(client, tmp_root):
    path = tmp_root / "uploads" / "broken.tif"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not a real tiff")
    resp = _upload(client, path)
    assert resp.status_code == 422, resp.text
    assert resp.json()["error"]["code"] == "corrupt_image"


def test_upload_empty_file_rejected(client):
    resp = client.post(
        "/api/v1/images/upload",
        files={"file": ("empty.tif", b"", "image/tiff")},
    )
    assert resp.status_code == 422, resp.text
    assert resp.json()["error"]["code"] == "validation_error"


def test_image_lifecycle_list_get_delete(client, optical_geotiff):
    upload = _upload(client, optical_geotiff("lifecycle.tif"))
    assert upload.status_code == 201, upload.text
    image_id = upload.json()["image"]["id"]

    listing = client.get("/api/v1/images")
    assert listing.status_code == 200
    assert any(i["id"] == image_id for i in listing.json())

    got = client.get(f"/api/v1/images/{image_id}")
    assert got.status_code == 200
    assert got.json()["id"] == image_id

    deleted = client.delete(f"/api/v1/images/{image_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    missing = client.get(f"/api/v1/images/{image_id}")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_upload_pair_reports_compatibility(client, optical_geotiff):
    a = optical_geotiff("pair_a.tif", seed=1)
    b = optical_geotiff("pair_b.tif", seed=2)
    with open(a, "rb") as fa, open(b, "rb") as fb:
        resp = client.post(
            "/api/v1/images/upload-pair",
            files={
                "file_a": ("a.tif", fa.read(), "image/tiff"),
                "file_b": ("b.tif", fb.read(), "image/tiff"),
            },
        )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert len(body["images"]) == 2
    assert isinstance(body["pair_compatibility"], dict)


def test_upload_pair_requires_both_files(client, optical_geotiff):
    a = optical_geotiff("pair_only_a.tif")
    with open(a, "rb") as fa:
        resp = client.post(
            "/api/v1/images/upload-pair",
            files={"file_a": ("a.tif", fa.read(), "image/tiff")},
        )
    assert resp.status_code == 422
