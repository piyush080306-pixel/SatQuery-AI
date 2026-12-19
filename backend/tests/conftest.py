"""Shared pytest fixtures for the SatQuery AI backend test-suite.

The environment is configured **before** importing the application so that the
module-level settings / engine singletons point at an isolated temporary
workspace (temp SQLite database, temp storage and checkpoint directories).

Nothing in the test-suite requires a GPU, Redis, a trained production model or
network access. Heavy optional models (the remote-sensing VLM) legitimately
report UNAVAILABLE and that behaviour is asserted rather than hidden.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

# --------------------------------------------------------------------------- #
# 1. Configure the environment before importing the app.
# --------------------------------------------------------------------------- #
_TMP_ROOT = Path(tempfile.mkdtemp(prefix="satquery_tests_")).resolve()

os.environ["ENVIRONMENT"] = "test"
os.environ["DEBUG"] = "false"
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP_ROOT / 'test.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(_TMP_ROOT / "storage")
os.environ["UPLOAD_DIR"] = str(_TMP_ROOT / "storage" / "uploads")
os.environ["PROCESSED_DIR"] = str(_TMP_ROOT / "storage" / "processed")
os.environ["RESULTS_DIR"] = str(_TMP_ROOT / "storage" / "results")
os.environ["REPORTS_DIR"] = str(_TMP_ROOT / "storage" / "reports")
os.environ["MODEL_CACHE_DIR"] = str(_TMP_ROOT / "cache")
os.environ["CHECKPOINTS_DIR"] = str(_TMP_ROOT / "checkpoints")
os.environ["CHANGE_DETECTION_CHECKPOINT"] = str(
    _TMP_ROOT / "checkpoints" / "change_detection" / "siamese_unet.pt"
)
os.environ["OPTICAL_SAR_CHECKPOINT"] = str(
    _TMP_ROOT / "checkpoints" / "optical_sar" / "fusion_net.pt"
)
os.environ["DATASET_DIR"] = str(_TMP_ROOT / "datasets")
os.environ["ALLOW_MODEL_DOWNLOAD"] = "false"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["ENABLE_BACKGROUND_TASKS"] = "false"
os.environ["MODEL_DEVICE"] = "cpu"

# --------------------------------------------------------------------------- #
# 2. Now import the application.
# --------------------------------------------------------------------------- #
import numpy as np  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import settings  # noqa: E402
from app.database.database import Base, SessionLocal, engine, init_db  # noqa: E402
from app.main import app  # noqa: E402

# --------------------------------------------------------------------------- #
# 3. Raster helpers
# --------------------------------------------------------------------------- #


def write_geotiff(
    path: str | Path,
    array: np.ndarray,
    *,
    crs: str | None = "EPSG:32633",
    transform: tuple[float, ...] | None = None,
    nodata: float | None = None,
    descriptions: list[str] | None = None,
    tags: dict | None = None,
):
    """Write a real GeoTIFF using rasterio (used to build upload fixtures)."""
    import rasterio
    from rasterio.transform import from_origin

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.asarray(array)
    if arr.ndim == 2:
        arr = arr[None, :, :]
    count, height, width = arr.shape
    if transform is None:
        transform = from_origin(500_000, 5_000_000, 10, 10)
    profile = {
        "driver": "GTiff",
        "count": count,
        "height": height,
        "width": width,
        "dtype": arr.dtype.name,
        "crs": crs,
        "transform": rasterio.transform.Affine(*transform),
        "nodata": nodata,
        "compress": "lzw",
    }
    with rasterio.open(path, "w", **profile) as ds:
        ds.write(arr)
        if descriptions:
            for i, desc in enumerate(descriptions, start=1):
                if desc:
                    ds.set_band_description(i, desc)
        if tags:
            ds.update_tags(**tags)
    return path


def make_optical_rgb(size: int = 64, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return (rng.random((3, size, size)) * 255).astype("uint8")


def make_sar(size: int = 64, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    # Positive, heavy-tailed values typical of backscatter intensity.
    return (rng.gamma(shape=2.0, scale=120.0, size=(1, size, size))).astype("float32")


@pytest.fixture(scope="session")
def tmp_root() -> Path:
    return _TMP_ROOT


@pytest.fixture(scope="session", autouse=True)
def _initialise_database():
    """Create the schema once for the whole session."""
    settings.ensure_directories()
    init_db()
    yield


@pytest.fixture(autouse=True)
def _isolate_database(_initialise_database):
    """Wipe per-test data (keeping the synced model registry)."""
    yield
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name == "model_registry":
                continue
            conn.execute(table.delete())


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture(scope="session")
def client() -> TestClient:
    """A single TestClient with the app lifespan executed once."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def geotiff():
    """Expose the GeoTIFF writer as a fixture."""
    return write_geotiff


@pytest.fixture()
def optical_geotiff(tmp_root: Path):
    """A stored-on-disk optical GeoTIFF (3 bands, described RGB)."""

    def _make(name: str = "optical.tif", *, size: int = 64, seed: int = 0, **kwargs):
        path = tmp_root / "fixtures" / name
        return write_geotiff(
            path,
            make_optical_rgb(size=size, seed=seed),
            descriptions=["red", "green", "blue"],
            tags={"SENSOR": "Sentinel-2"},
            **kwargs,
        )

    return _make


@pytest.fixture()
def sar_geotiff(tmp_root: Path):
    """A stored-on-disk SAR GeoTIFF (1 band, VV polarisation)."""

    def _make(name: str = "sar.tif", *, size: int = 64, seed: int = 0, **kwargs):
        path = tmp_root / "fixtures" / name
        return write_geotiff(
            path,
            make_sar(size=size, seed=seed),
            descriptions=["VV"],
            tags={"SENSOR": "Sentinel-1"},
            **kwargs,
        )

    return _make


@pytest.fixture()
def store_image(db):
    """Persist an on-disk raster into the DB via the real upload service."""
    from app.services import upload_service

    def _store(path: Path, *, filename: str | None = None, **kwargs):
        image, report = upload_service.store_and_validate(
            db,
            filename=filename or path.name,
            content=path.read_bytes(),
            **kwargs,
        )
        db.commit()
        db.refresh(image)
        return image, report

    return _store


@pytest.fixture(scope="session")
def change_checkpoint(_initialise_database) -> str:
    """Train a tiny real Siamese U-Net checkpoint once for the session."""
    from app.training.dataset_loader import make_synthetic_change_dataset
    from app.training.finetuning import TrainingConfig, train_change_detector

    samples = make_synthetic_change_dataset(n=8, size=32, seed=7)
    config = TrainingConfig(
        model_name="siamese_unet",
        dataset="synthetic_dev",
        epochs=1,
        batch_size=2,
        patch_size=32,
        seed=7,
    )
    meta = train_change_detector(samples, config, settings.CHANGE_DETECTION_CHECKPOINT)
    assert Path(settings.CHANGE_DETECTION_CHECKPOINT).exists()
    return meta["checkpoint_path"]


@pytest.fixture(scope="session")
def fusion_checkpoint(_initialise_database) -> str:
    """Train a tiny real optical-SAR fusion checkpoint once for the session."""
    from app.training.dataset_loader import make_synthetic_fusion_dataset
    from app.training.finetuning import TrainingConfig, train_fusion_network

    samples = make_synthetic_fusion_dataset(n=8, size=32, num_classes=6, seed=11)
    config = TrainingConfig(
        model_name="fusion_net",
        dataset="synthetic_dev",
        epochs=1,
        batch_size=2,
        patch_size=32,
        num_classes=6,
        seed=11,
    )
    meta = train_fusion_network(samples, config, settings.OPTICAL_SAR_CHECKPOINT)
    assert Path(settings.OPTICAL_SAR_CHECKPOINT).exists()
    return meta["checkpoint_path"]
