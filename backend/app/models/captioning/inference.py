"""Remote-sensing image captioning prompts and helpers."""
from __future__ import annotations

from typing import Any

SHORT_CAPTION_PROMPT = (
    "You are a remote-sensing image analyst. Write ONE concise sentence (max 30 words) "
    "captions for this satellite image, describing the dominant land cover and any "
    "prominent features. Base it only on what is visible."
)

DETAILED_CAPTION_PROMPT = (
    "You are a remote-sensing image analyst. Describe this satellite image in detail: "
    "dominant land-cover types, water bodies, vegetation, built-up areas, transport "
    "infrastructure, and their approximate spatial arrangement. Do not invent place "
    "names, coordinates, or features that are not visible."
)

LAND_COVER_PROMPT = (
    "List the land-cover categories visible in this satellite image as a comma-separated "
    "list of short labels (e.g. cropland, water, built-up, forest, bare soil). "
    "Only include categories you can actually see."
)

CANONICAL_LAND_COVER = [
    "cropland", "water", "built-up", "forest", "shrubland", "grassland",
    "bare soil", "wetland", "snow", "sand", "road", "airport", "industrial",
]


def parse_caption(text: str) -> str:
    return " ".join(text.strip().split())


def parse_land_cover(text: str) -> list[str]:
    """Extract canonical land-cover categories from free text (no invention)."""
    lowered = text.lower()
    found: list[str] = []
    for category in CANONICAL_LAND_COVER:
        if category in lowered and category not in found:
            found.append(category)
    return found


def build_caption_payload(short: str, detailed: str | None, categories: list[str]) -> dict[str, Any]:
    return {
        "caption": parse_caption(short),
        "detailed_description": parse_caption(detailed) if detailed else None,
        "land_cover_categories": categories,
    }
