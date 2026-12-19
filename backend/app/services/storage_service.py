"""Secure storage helpers.

All stored artefacts live under the configured storage directories. Filenames
are sanitised and namespaced by an opaque id so that user input can never
escape the storage root (path traversal is rejected).
"""
from __future__ import annotations

import re
import uuid
from pathlib import Path

from app.config import settings
from app.core.exceptions import ValidationError
from app.core.logging import get_logger

logger = get_logger(__name__)

_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitise_filename(filename: str) -> str:
    name = Path(filename).name  # strip any directory components
    name = _SAFE.sub("_", name).strip("._") or "upload"
    return name[:180]


def _ensure_within(base: Path, candidate: Path) -> Path:
    base = base.resolve()
    candidate = candidate.resolve()
    if base != candidate and base not in candidate.parents:
        raise ValidationError("Resolved path escapes the storage root.")
    return candidate


def upload_path(filename: str, *, subdir: str | None = None) -> Path:
    safe = sanitise_filename(filename)
    unique = f"{uuid.uuid4().hex[:12]}_{safe}"
    base = Path(settings.UPLOAD_DIR)
    target = base / subdir / unique if subdir else base / unique
    target.parent.mkdir(parents=True, exist_ok=True)
    return _ensure_within(base, target)


def processed_path(name: str) -> Path:
    base = Path(settings.PROCESSED_DIR)
    base.mkdir(parents=True, exist_ok=True)
    return _ensure_within(base, base / sanitise_filename(name))


def results_path(name: str) -> Path:
    base = Path(settings.RESULTS_DIR)
    base.mkdir(parents=True, exist_ok=True)
    return _ensure_within(base, base / sanitise_filename(name))


def reports_path(name: str) -> Path:
    base = Path(settings.REPORTS_DIR)
    base.mkdir(parents=True, exist_ok=True)
    return _ensure_within(base, base / sanitise_filename(name))


def delete_artifact(path: str | None) -> bool:
    """Delete a stored artefact; refuses to leave the storage roots."""
    if not path:
        return False
    p = Path(path)
    roots = [Path(settings.STORAGE_DIR).resolve()]
    try:
        resolved = p.resolve()
    except OSError:
        return False
    if not any(root == resolved or root in resolved.parents for root in roots):
        logger.warning("delete_refused_outside_storage", path=str(p))
        return False
    if resolved.exists():
        resolved.unlink()
        return True
    return False
