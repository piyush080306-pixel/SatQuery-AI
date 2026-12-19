"""Checkpoint save/load with provenance.

Every checkpoint is stored as a ``.pt`` file containing::

    {"state_dict": ..., "meta": {...}}

``meta`` records the architecture config, training configuration, dataset,
epochs, metrics and a content hash so that the model registry can expose
genuine checkpoint provenance (project RULE 3/4/15).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from pathlib import Path
from typing import Any

from app.core.exceptions import ModelUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def save_checkpoint(path: str | Path, state_dict: Any, meta: dict[str, Any]) -> dict[str, Any]:
    """Persist a checkpoint plus provenance; returns the enriched metadata."""
    try:
        import torch
    except Exception as exc:  # pragma: no cover
        raise ModelUnavailableError(f"PyTorch is required to save checkpoints ({exc})") from exc

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {
        **meta,
        "saved_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "framework": f"pytorch-{torch.__version__}",
    }
    torch.save({"state_dict": state_dict, "meta": meta}, path)
    meta["checkpoint_path"] = str(path)
    meta["sha256"] = _sha256_file(path)
    meta["size_bytes"] = path.stat().st_size
    # Sidecar metadata for humans and the API.
    (path.with_suffix(path.suffix + ".meta.json")).write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )
    logger.info("checkpoint_saved", path=str(path), sha256=meta["sha256"][:12])
    return meta


def load_checkpoint(path: str | Path) -> tuple[Any, dict[str, Any]]:
    """Load ``(state_dict, meta)`` from a checkpoint file."""
    try:
        import torch
    except Exception as exc:  # pragma: no cover
        raise ModelUnavailableError(f"PyTorch is required to load checkpoints ({exc})") from exc

    path = Path(path)
    if not path.exists():
        raise ModelUnavailableError(f"Checkpoint not found: {path}")
    payload = torch.load(path, map_location="cpu", weights_only=False)
    if isinstance(payload, dict) and "state_dict" in payload:
        return payload["state_dict"], payload.get("meta", {})
    # Raw state_dict fallback (no provenance available).
    return payload, {}


def read_metadata(path: str | Path) -> dict[str, Any]:
    """Read provenance without loading tensors."""
    path = Path(path)
    sidecar = path.with_suffix(path.suffix + ".meta.json")
    if sidecar.exists():
        return json.loads(sidecar.read_text(encoding="utf-8"))
    return {}
