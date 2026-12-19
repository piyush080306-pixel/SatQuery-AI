"""Application configuration.

All settings are environment-driven (12-factor). Values are read from the
process environment and, for local development, from a ``.env`` file at the
backend root. Nothing here contains real secrets.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Strongly-typed application settings."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- General -----------------------------------------------------------
    APP_NAME: str = "SatQuery AI Backend"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # --- Database ----------------------------------------------------------
    # Local development defaults to SQLite so the stack runs with zero external
    # services. Set DATABASE_URL to a PostgreSQL/PostGIS DSN for production.
    DATABASE_URL: str = f"sqlite:///{(BACKEND_ROOT / 'storage' / 'satquery.db').as_posix()}"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10

    # --- Redis / Celery ----------------------------------------------------
    REDIS_URL: str = "redis://localhost:6379/0"
    ENABLE_BACKGROUND_TASKS: bool = True
    # When Redis is unreachable the API falls back to in-process background
    # tasks so the system remains functional in local development.
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # --- Security ----------------------------------------------------------
    SECRET_KEY: str = "change-me-in-production-please-use-a-long-random-string"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174"
    # Dev convenience: Vite shifts to the next free port when 5173 is taken, so
    # this regex also accepts any localhost/127.0.0.1 origin regardless of port.
    # Set to "" to disable (recommended for production).
    CORS_ORIGIN_REGEX: str = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
    RATE_LIMIT_DEFAULT: str = "240/minute"
    RATE_LIMIT_ENABLED: bool = True
    ALLOW_ANONYMOUS: bool = True  # single-tenant research console

    # --- Storage -----------------------------------------------------------
    STORAGE_DIR: str = str(BACKEND_ROOT / "storage")
    UPLOAD_DIR: str = str(BACKEND_ROOT / "storage" / "uploads")
    PROCESSED_DIR: str = str(BACKEND_ROOT / "storage" / "processed")
    RESULTS_DIR: str = str(BACKEND_ROOT / "storage" / "results")
    REPORTS_DIR: str = str(BACKEND_ROOT / "storage" / "reports")

    MAX_UPLOAD_SIZE_MB: int = 1024  # 1 GB
    MAX_IMAGE_DIMENSION: int = 20000

    # --- Models ------------------------------------------------------------
    MODEL_DEVICE: Literal["auto", "cpu", "cuda", "mps"] = "auto"
    MODEL_CACHE_DIR: str = str(BACKEND_ROOT / "checkpoints")
    CHECKPOINTS_DIR: str = str(BACKEND_ROOT / "checkpoints")
    DATASET_DIR: str = str(BACKEND_ROOT / "datasets")
    ENABLE_GPU: bool = True
    MODEL_IDLE_UNLOAD_SECONDS: int = 900
    INFERENCE_TIMEOUT_SECONDS: int = 300

    # Which VLM backbone to use for VQA / captioning / grounding. Must be a
    # genuinely remote-sensing-adapted checkpoint to satisfy the project rules.
    VQA_MODEL_ID: str = "MBZUAI/GeoChat-7B"  # requires GPU + HF access
    CAPTION_MODEL_ID: str = "MBZUAI/GeoChat-7B"
    GROUNDING_MODEL_ID: str = "MBZUAI/GeoChat-7B"
    HF_TOKEN: str = ""
    ALLOW_MODEL_DOWNLOAD: bool = False

    # Change detection / fusion checkpoints (trained locally by our scripts)
    CHANGE_DETECTION_CHECKPOINT: str = str(
        BACKEND_ROOT / "checkpoints" / "change_detection" / "siamese_unet_levir_v2.pt"
    )
    OPTICAL_SAR_CHECKPOINT: str = str(BACKEND_ROOT / "checkpoints" / "optical_sar" / "fusion_net.pt")

    # --- Processing --------------------------------------------------------
    TILE_SIZE: int = 512
    DEFAULT_CHANGE_THRESHOLD: float = 0.75
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = False

    # --- Validators --------------------------------------------------------
    @field_validator("STORAGE_DIR", "UPLOAD_DIR", "PROCESSED_DIR", "RESULTS_DIR",
                     "REPORTS_DIR", "MODEL_CACHE_DIR", "CHECKPOINTS_DIR", "DATASET_DIR")
    @classmethod
    def _expand(cls, v: str) -> str:
        return str(Path(os.path.expandvars(v)).expanduser())

    # --- Derived helpers ---------------------------------------------------
    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def cors_origin_regex_value(self) -> str | None:
        return self.CORS_ORIGIN_REGEX.strip() or None

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def max_upload_size_label(self) -> str:
        """Human-readable upload cap, e.g. ``1 GB`` or ``512 MB``."""
        mb = self.MAX_UPLOAD_SIZE_MB
        if mb >= 1024 and mb % 1024 == 0:
            return f"{mb // 1024} GB"
        return f"{mb} MB"

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")

    def ensure_directories(self) -> None:
        for d in (self.STORAGE_DIR, self.UPLOAD_DIR, self.PROCESSED_DIR,
                  self.RESULTS_DIR, self.REPORTS_DIR, self.MODEL_CACHE_DIR,
                  self.CHECKPOINTS_DIR, self.DATASET_DIR):
            Path(d).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings


settings = get_settings()
