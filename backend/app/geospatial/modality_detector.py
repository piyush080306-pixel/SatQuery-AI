"""Satellite image modality detection.

Classifies an input as OPTICAL, MULTISPECTRAL, SAR or UNKNOWN using
*evidence*, not guesswork:

1. An explicit user- or dataset-supplied modality always wins.
2. Sensor/platform metadata (Sentinel-1 → SAR, Sentinel-2/Landsat → optical).
3. Band descriptions / polarization naming (VV, VH, HH, HV → SAR).
4. Band count + value-distribution characteristics as a weak, documented
   fallback that only ever yields UNKNOWN when ambiguous.

Sensor identity is never inferred from image dimensions or file extension.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)

OPTICAL = "OPTICAL"
MULTISPECTRAL = "MULTISPECTRAL"
SAR = "SAR"
UNKNOWN = "UNKNOWN"

_SAR_SENSOR_HINTS = ("sentinel-1", "sentinel1", "s1", "radarsat", "terrasar", "alos",
                     "palsar", "cosmo", "iceye", "saocom", "nisar", "gaofen-3", "sar")
_OPTICAL_SENSOR_HINTS = ("sentinel-2", "sentinel2", "s2", "landsat", "modis", "worldview",
                         "planet", "spot", "rapideye", "gaofen-1", "gaofen-2", "quickbird",
                         "ikonos", "naip", "cbers")
_SAR_BAND_TOKENS = {"vv", "vh", "hh", "hv", "vv+vh", "vv/vh", "hh+hv", "sigma0", "gamma0",
                    "beta0", "amplitude", "intensity"}
_OPTICAL_BAND_TOKENS = {"red", "green", "blue", "nir", "swir", "coastal", "rededge",
                        "red_edge", "pan", "panchromatic", "cirrus", "b", "r", "g"}


@dataclass
class ModalityResult:
    modality: str
    confidence: float          # 0..1 heuristic certainty (NOT a model probability)
    evidence: list[str] = field(default_factory=list)
    needs_confirmation: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "modality": self.modality,
            "confidence": self.confidence,
            "evidence": self.evidence,
            "needs_confirmation": self.needs_confirmation,
        }


def _norm(values: list[str]) -> set[str]:
    return {str(v).strip().lower() for v in values if v}


def detect_modality(
    *,
    metadata: dict[str, Any] | None = None,
    band_descriptions: list[str] | None = None,
    explicit_modality: str | None = None,
    array: np.ndarray | None = None,
) -> ModalityResult:
    """Return a :class:`ModalityResult` for the given evidence."""
    metadata = metadata or {}
    band_descriptions = band_descriptions or list(metadata.get("band_descriptions") or [])
    evidence: list[str] = []

    # 1. Explicit declaration.
    if explicit_modality:
        declared = explicit_modality.upper()
        if declared in {OPTICAL, MULTISPECTRAL, SAR, UNKNOWN}:
            return ModalityResult(declared, 1.0, [f"explicit modality supplied: {declared}"])

    # 2. Sensor metadata.
    sensor = str(metadata.get("sensor") or "").lower()
    tags = metadata.get("tags") or {}
    sensor_blob = " ".join(str(tags.get(k, "")) for k in ("sensor", "SENSOR", "SPACECRAFT_NAME",
                                                          "PLATFORM", "INSTRUMENT", "MISSION")).lower()
    combined_sensor = f"{sensor} {sensor_blob}".strip()
    if combined_sensor:
        if any(h in combined_sensor for h in _SAR_SENSOR_HINTS):
            evidence.append(f"sensor metadata indicates SAR ({combined_sensor.strip()})")
            return ModalityResult(SAR, 0.95, evidence)
        if any(h in combined_sensor for h in _OPTICAL_SENSOR_HINTS):
            evidence.append(f"sensor metadata indicates optical ({combined_sensor.strip()})")
            bands = metadata.get("band_count")
            mod = MULTISPECTRAL if isinstance(bands, int) and bands > 4 else OPTICAL
            return ModalityResult(mod, 0.9, evidence)

    # 3. Band / polarization naming.
    band_set = _norm(band_descriptions)
    if band_set & _SAR_BAND_TOKENS:
        evidence.append(f"SAR polarization band names present: {sorted(band_set & _SAR_BAND_TOKENS)}")
        return ModalityResult(SAR, 0.9, evidence)

    # Explicit metadata polarization key.
    pol = str(tags.get("polarization") or metadata.get("polarization") or "").lower()
    if pol and any(tok in pol for tok in ("vv", "vh", "hh", "hv")):
        evidence.append(f"polarization metadata: {pol}")
        return ModalityResult(SAR, 0.9, evidence)

    representation = str(tags.get("representation") or "").lower()
    if representation in {"db", "decibel", "sigma0", "gamma0"}:
        evidence.append(f"backscatter representation metadata: {representation}")
        return ModalityResult(SAR, 0.75, evidence)

    # 4. Weak statistical fallback (only to distinguish SAR-like from optical-like).
    if array is not None and array.size:
        arr = np.asarray(array, dtype=np.float64)
        finite = arr[np.isfinite(arr)]
        if finite.size:
            nonneg = bool((finite >= 0).all())
            skew = float(np.mean(((finite - finite.mean()) / (finite.std() + 1e-9)) ** 3))
            if nonneg and skew > 3.0:
                evidence.append(
                    "value distribution is strictly non-negative with heavy right skew "
                    "(consistent with backscatter intensity); treated as weak evidence"
                )
                return ModalityResult(SAR, 0.55, evidence, needs_confirmation=True)

    # 5. Optical band naming fallback.
    if band_set & _OPTICAL_BAND_TOKENS:
        bands = metadata.get("band_count")
        mod = MULTISPECTRAL if isinstance(bands, int) and bands >= 4 else OPTICAL
        evidence.append(f"optical band names present: {sorted(band_set & _OPTICAL_BAND_TOKENS)}")
        return ModalityResult(mod, 0.7, evidence)

    evidence.append("insufficient metadata to determine modality")
    return ModalityResult(UNKNOWN, 0.0, evidence, needs_confirmation=True)
