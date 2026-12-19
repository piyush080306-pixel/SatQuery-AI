"""Input analyzer.

Inspects the supplied image identifiers and reports observable facts about
them: how many there are, their modalities, whether they form an optical/SAR
pair, whether they are plausibly bi-temporal, and any metadata gaps.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.database import models


@dataclass
class InputAnalysis:
    image_count: int
    image_ids: list[str] = field(default_factory=list)
    modalities: list[str] = field(default_factory=list)
    missing_ids: list[str] = field(default_factory=list)
    has_optical: bool = False
    has_sar: bool = False
    is_optical_sar_pair: bool = False
    is_bitemporal_candidate: bool = False
    acquisition_dates: list[str | None] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "image_count": self.image_count, "image_ids": self.image_ids,
            "modalities": self.modalities, "missing_ids": self.missing_ids,
            "has_optical": self.has_optical, "has_sar": self.has_sar,
            "is_optical_sar_pair": self.is_optical_sar_pair,
            "is_bitemporal_candidate": self.is_bitemporal_candidate,
            "acquisition_dates": self.acquisition_dates,
            "warnings": self.warnings,
        }


def analyze_inputs(db: Session, image_ids: list[str]) -> InputAnalysis:
    ids = [i for i in (image_ids or []) if i]
    found: list[models.SatelliteImage] = []
    missing: list[str] = []

    for image_id in ids:
        image = db.get(models.SatelliteImage, image_id)
        if image is None:
            # Fall back to filename lookup (frontend may send filenames).
            image = db.query(models.SatelliteImage).filter(
                models.SatelliteImage.filename == image_id
            ).first()
        if image is None:
            missing.append(image_id)
        else:
            found.append(image)

    modalities = [i.modality for i in found]
    optical = [m for m in modalities if m in {"OPTICAL", "MULTISPECTRAL"}]
    sar = [m for m in modalities if m == "SAR"]

    analysis = InputAnalysis(
        image_count=len(found),
        image_ids=[i.id for i in found],
        modalities=modalities,
        missing_ids=missing,
        has_optical=bool(optical),
        has_sar=bool(sar),
        is_optical_sar_pair=bool(optical) and bool(sar),
        is_bitemporal_candidate=len(found) >= 2,
        acquisition_dates=[
            i.acquisition_date.isoformat() if i.acquisition_date else None for i in found
        ],
    )

    if missing:
        analysis.warnings.append(f"Unknown image ids: {missing}")
    if len(found) >= 2 and not analysis.is_optical_sar_pair:
        dates = [i.acquisition_date for i in found if i.acquisition_date]
        if len(dates) < len(found):
            analysis.warnings.append(
                "Acquisition date missing for at least one image; bi-temporal "
                "ordering cannot be verified."
            )
    return analysis
