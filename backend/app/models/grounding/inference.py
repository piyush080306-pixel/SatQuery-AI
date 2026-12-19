"""Text-guided grounding parsing utilities.

Remote-sensing grounding VLMs (e.g. GeoChat) emit special tokens for regions,
typically ``<loc>...</loc>`` or JSON-like coordinate tuples. This module parses
several common conventions and returns only boxes that were actually produced
by the model. If nothing parseable is found, an empty list is returned and the
caller is expected to surface that as a warning rather than inventing boxes.
"""
from __future__ import annotations

import json
import re
from typing import Any

# <loc>x1,y1,x2,y2</loc>  (GeoChat style)
_LOC_TOKEN = re.compile(r"<loc>\s*\(?\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*\)?\s*</loc>")
# (x1,y1,x2,y2) or [x1,y1,x2,y2]
_TUPLE = re.compile(r"[\(\[]\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*[\)\]]")
# JSON array of objects with bbox / box / xyxy
_JSON_BLOCK = re.compile(r"\[.*\]", re.DOTALL)


def build_grounding_prompt(query: str) -> str:
    return (
        "You are a remote-sensing image analyst. Locate every instance of the "
        f"following object in the satellite image: '{query.strip()}'.\n"
        "Return one line per instance in the format "
        "<loc>x1,y1,x2,y2</loc> followed by a short label. "
        "Coordinates are pixel coordinates with the origin at the top-left. "
        "If the object is not present, reply exactly: NOT_FOUND."
    )


def _normalise_box(coords: list[float], width: int, height: int) -> dict[str, float]:
    x1, y1, x2, y2 = coords
    # Some models emit normalised 0..1 coordinates; detect and scale.
    if max(coords) <= 1.0 and min(coords) >= 0.0:
        x1, x2 = x1 * width, x2 * width
        y1, y2 = y1 * height, y2 * height
    left, right = sorted((max(0.0, min(float(width), x1)),
                          max(0.0, min(float(width), x2))))
    top, bottom = sorted((max(0.0, min(float(height), y1)),
                          max(0.0, min(float(height), y2))))
    return {
        "x_min": float(left), "y_min": float(top),
        "x_max": float(right), "y_max": float(bottom),
        "width": float(right - left), "height": float(bottom - top),
    }


def parse_grounding_output(text: str, width: int, height: int) -> tuple[list[dict[str, Any]], bool]:
    """Return (detections, not_found). ``detections`` is never fabricated."""
    if "NOT_FOUND" in text.upper():
        return [], True

    detections: list[dict[str, Any]] = []

    # JSON block first (richest).
    json_match = _JSON_BLOCK.search(text)
    if json_match:
        try:
            parsed = json.loads(json_match.group(0))
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict):
                        box = item.get("bbox") or item.get("box") or item.get("xyxy")
                        if isinstance(box, (list, tuple)) and len(box) == 4:
                            detections.append({
                                "label": item.get("label") or item.get("name") or "object",
                                "score": item.get("score"),
                                "box": _normalise_box([float(v) for v in box], width, height),
                            })
        except (json.JSONDecodeError, ValueError, TypeError):
            pass

    if detections:
        return detections, False

    for match in _LOC_TOKEN.finditer(text):
        coords = [float(g) for g in match.groups()]
        detections.append({"label": "object", "score": None,
                           "box": _normalise_box(coords, width, height)})

    if not detections:
        for match in _TUPLE.finditer(text):
            coords = [float(g) for g in match.groups()]
            if len(coords) == 4:
                detections.append({"label": "object", "score": None,
                                   "box": _normalise_box(coords, width, height)})

    return detections, False
