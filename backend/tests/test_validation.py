"""Geospatial validation, modality detection, alignment and preprocessing."""
from __future__ import annotations

import numpy as np
import pytest

from app.core.exceptions import CorruptImageError, UnsupportedFormatError
from app.geospatial.image_alignment import align_pair
from app.geospatial.image_validator import detect_format, validate_upload
from app.geospatial.modality_detector import detect_modality
from app.geospatial.preprocessing import (
    detect_sar_representation,
    linear_to_db,
    preprocess_optical,
    preprocess_sar,
    to_rgb,
)
from app.geospatial.raster_loader import RasterData, open_raster
from app.geospatial.resampling import resample_to_shape

from tests.conftest import make_optical_rgb, make_sar, write_geotiff


# --------------------------------------------------------------------------- #
# Modality detection
# --------------------------------------------------------------------------- #

def test_explicit_modality_wins():
    result = detect_modality(explicit_modality="SAR", metadata={"sensor": "Sentinel-2"})
    assert result.modality == "SAR"
    assert result.confidence == 1.0


def test_sar_detected_from_polarisation_band_names():
    result = detect_modality(band_descriptions=["VV", "VH"])
    assert result.modality == "SAR"
    assert result.confidence >= 0.9


def test_optical_detected_from_band_names():
    result = detect_modality(band_descriptions=["red", "green", "blue"], metadata={"band_count": 3})
    assert result.modality == "OPTICAL"


def test_multispectral_detected_from_band_count():
    result = detect_modality(
        band_descriptions=["red", "green", "blue", "nir"],
        metadata={"band_count": 4},
    )
    assert result.modality == "MULTISPECTRAL"


def test_unknown_when_insufficient_evidence():
    result = detect_modality()
    assert result.modality == "UNKNOWN"
    assert result.needs_confirmation is True


# --------------------------------------------------------------------------- #
# Format detection / validation
# --------------------------------------------------------------------------- #

def test_detect_format_from_magic_bytes(tmp_root):
    tif = write_geotiff(tmp_root / "fmt" / "a.tif", make_optical_rgb(16))
    assert detect_format(tif) == "TIFF"

    # A file whose extension lies about its content.
    lying = tmp_root / "fmt" / "b.tif"
    lying.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    assert detect_format(lying) == "PNG"


def test_validate_geotiff_returns_metadata(tmp_root):
    tif = write_geotiff(
        tmp_root / "val" / "scene.tif",
        make_optical_rgb(48),
        descriptions=["red", "green", "blue"],
        tags={"SENSOR": "Sentinel-2"},
    )
    report = validate_upload(tif)
    assert report.valid is True
    assert report.format == "GEOTIFF"
    assert report.modality == "OPTICAL"
    assert report.width == 48 and report.height == 48
    assert report.bands == 3
    assert report.crs is not None
    assert report.geospatial_metadata_available is True
    assert report.checksum


def test_unsupported_extension_rejected(tmp_root):
    path = tmp_root / "val" / "note.txt"
    path.write_bytes(b"not an image")
    with pytest.raises(UnsupportedFormatError):
        validate_upload(path)


def test_png_requires_benchmark_mode(tmp_root):
    from PIL import Image

    path = tmp_root / "val" / "photo.png"
    Image.fromarray(make_optical_rgb(32).transpose(1, 2, 0)).save(path)

    with pytest.raises(UnsupportedFormatError):
        validate_upload(path)

    report = validate_upload(path, benchmark_mode=True)
    assert report.format == "PNG"
    assert report.geospatial_metadata_available is False


def test_corrupt_header_rejected(tmp_root):
    path = tmp_root / "val" / "broken.tif"
    path.write_bytes(b"not really a tiff at all")
    with pytest.raises(CorruptImageError):
        validate_upload(path)


# --------------------------------------------------------------------------- #
# Raster loading / resampling / preprocessing
# --------------------------------------------------------------------------- #

def test_open_raster_roundtrip(tmp_root):
    tif = write_geotiff(tmp_root / "load" / "r.tif", make_optical_rgb(24), tags={"SENSOR": "Sentinel-2"})
    raster = open_raster(tif)
    assert raster.array.shape == (3, 24, 24)
    assert raster.crs is not None
    assert raster.width == 24 and raster.height == 24


def test_resample_to_shape():
    raster = RasterData(array=make_optical_rgb(20).astype("float32"))
    result = resample_to_shape(raster, 10, 30)
    assert result.raster.array.shape == (3, 10, 30)
    assert result.original_shape == (20, 20)


def test_preprocess_optical_normalises():
    raster = RasterData(array=make_optical_rgb(32).astype("float32"), dtype="uint8")
    result = preprocess_optical(raster, normalize=True)
    assert result.array.shape == (3, 32, 32)
    assert result.array.min() >= 0.0
    assert result.array.max() <= 1.0
    assert result.meta["normalized"] is True


def test_to_rgb_uint8():
    raster = RasterData(array=make_optical_rgb(16).astype("float32"))
    result = to_rgb(raster)
    assert result.array.shape == (16, 16, 3)
    assert result.array.dtype == np.uint8


def test_sar_representation_detection_and_conversion():
    negative = RasterData(array=np.full((1, 8, 8), -12.0, dtype="float32"))
    assert detect_sar_representation(negative) == "dB"

    linear = linear_to_db(np.array([1.0, 10.0, 100.0], dtype="float32"))
    assert np.allclose(linear, [0.0, 10.0, 20.0], atol=1e-4)


def test_preprocess_sar_produces_normalised_cube():
    raster = RasterData(array=make_sar(24), dtype="float32", band_descriptions=["VV"])
    result = preprocess_sar(raster, normalize=True)
    assert result.array.shape == (1, 24, 24)
    assert 0.0 <= result.array.min() and result.array.max() <= 1.0
    assert result.meta["bands"] == 1


# --------------------------------------------------------------------------- #
# Alignment
# --------------------------------------------------------------------------- #

def test_align_pair_compatible_same_grid(tmp_root):
    a = write_geotiff(tmp_root / "align" / "a.tif", make_optical_rgb(32, seed=1))
    b = write_geotiff(tmp_root / "align" / "b.tif", make_optical_rgb(32, seed=2))
    result = align_pair(open_raster(a), open_raster(b))
    assert result.compatible is True
    assert result.raster_a.array.shape[-2:] == result.raster_b.array.shape[-2:]
    assert result.overlap_fraction > 0.9


def test_align_pair_without_crs_uses_pixel_dimensions():
    raster_a = RasterData(
        array=make_optical_rgb(16), transform=(1, 0, 0, 0, 1, 0), crs=None
    )
    raster_b = RasterData(
        array=make_optical_rgb(16, seed=2), transform=(1, 0, 0, 0, 1, 0), crs=None
    )

    result = align_pair(raster_a, raster_b)

    assert result.compatible is True
    assert result.raster_a.array.shape[-2:] == result.raster_b.array.shape[-2:]
    assert "dimension_align" in result.steps
    assert any("Missing CRS" in warning for warning in result.warnings)


def test_align_pair_non_overlapping_raises(tmp_root):
    from rasterio.transform import from_origin

    from app.core.exceptions import IncompatibleImagesError

    a = write_geotiff(
        tmp_root / "align" / "far_a.tif", make_optical_rgb(16),
        transform=tuple(from_origin(0, 1_000_000, 10, 10)),
    )
    b = write_geotiff(
        tmp_root / "align" / "far_b.tif", make_optical_rgb(16),
        transform=tuple(from_origin(9_000_000, 9_000_000, 10, 10)),
    )
    with pytest.raises(IncompatibleImagesError):
        align_pair(open_raster(a), open_raster(b))


def test_align_pair_resolution_mismatch_is_incompatible(tmp_root):
    from rasterio.transform import from_origin

    # Same geographic footprint but a 20x resolution difference.
    a = write_geotiff(
        tmp_root / "align" / "res_a.tif", make_optical_rgb(16),
        transform=tuple(from_origin(500_000, 5_000_000, 10, 10)),
    )
    b = write_geotiff(
        tmp_root / "align" / "res_b.tif", make_optical_rgb(16),
        transform=tuple(from_origin(500_000, 5_000_000, 200, 200)),
    )
    result = align_pair(open_raster(a), open_raster(b))
    assert result.compatible is False
    assert result.errors
