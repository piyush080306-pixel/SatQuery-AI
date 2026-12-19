"""Query analyzer.

Extracts observable intent signals from a natural-language query: the
requested analytical task, referenced objects, and any explicit parameters.
This is *not* a hidden reasoning chain; it is a transparent, rule-based intent
classifier whose output is recorded in the execution trace.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

# Ordered keyword rules: first match wins within each category.
_TASK_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("TEXT_GROUNDED_DETECTION", (
        "locate", "locat", "find the", "where is", "where are", "highlight",
        "detect the", "ground", "bounding box", "draw a box", "point to",
    )),
    ("IMAGE_CAPTIONING", (
        "caption", "describe the scene", "scene description", "summarise",
        "summarize", "what is in this image", "give an overview", "describe this image",
    )),
    ("BI_TEMPORAL_CHANGE", (
        "change", "changed", "difference", "compare", "before and after",
        "temporal", "what is new", "what appeared", "what disappeared",
    )),
    ("OPTICAL_SAR_FUSION", (
        "fusion", "fuse", "optical and sar", "sar and optical", "joint analysis",
        "combine optical", "cross-modal", "multimodal",
    )),
    ("SINGLE_IMAGE_VQA", (
        "how many", "is there", "are there", "what is", "what are", "which",
        "count", "identify", "classify", "land cover", "land-cover",
    )),
]

_OBJECT_PATTERNS = [
    r"(?:locate|find|detect|highlight|ground)\s+(?:the\s+|a\s+|an\s+)?([a-z][a-z\s\-]{2,40}?)(?:\s+in\s+|\s+on\s+|\.|,|$)",
    r"where\s+(?:is|are)\s+(?:the\s+|a\s+|an\s+)?([a-z][a-z\s\-]{2,40}?)(?:\?|\.|,|$)",
]


@dataclass
class QueryAnalysis:
    query: str
    task: str
    task_confidence: str          # "high" | "medium" | "low"
    matched_keywords: list[str] = field(default_factory=list)
    referenced_objects: list[str] = field(default_factory=list)
    explicit_parameters: dict[str, Any] = field(default_factory=dict)
    signals: dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query, "task": self.task,
            "task_confidence": self.task_confidence,
            "matched_keywords": self.matched_keywords,
            "referenced_objects": self.referenced_objects,
            "explicit_parameters": self.explicit_parameters,
            "signals": self.signals,
        }


def analyze_query(query: str) -> QueryAnalysis:
    q = (query or "").lower().strip()

    matched: list[str] = []
    task = "SINGLE_IMAGE_VQA"
    confidence = "low"
    for candidate_task, keywords in _TASK_RULES:
        hits = [k for k in keywords if k in q]
        if hits:
            task = candidate_task
            matched = hits
            confidence = "high" if len(hits) >= 2 else "medium"
            break

    objects: list[str] = []
    for pattern in _OBJECT_PATTERNS:
        for m in re.finditer(pattern, q):
            obj = m.group(1).strip(" .,")
            if obj and obj not in objects and len(obj) > 2:
                objects.append(obj)

    params: dict[str, Any] = {}
    threshold_match = re.search(r"threshold\s*(?:=|of|:)?\s*(0?\.\d+|\d+%)", q)
    if threshold_match:
        raw = threshold_match.group(1)
        params["threshold"] = float(raw.rstrip("%")) / 100 if raw.endswith("%") else float(raw)
    if "detailed" in q or "in detail" in q:
        params["detailed"] = True

    signals = {
        "asks_for_change": any(k in q for k in ("change", "changed", "difference", "compare")),
        "asks_for_caption": any(k in q for k in ("caption", "describe", "overview")),
        "asks_for_location": any(k in q for k in ("locate", "where", "find", "highlight")),
        "asks_for_count": "how many" in q or "count" in q,
        "mentions_optical": "optical" in q,
        "mentions_sar": "sar" in q or "radar" in q,
        "mentions_multimodal": any(k in q for k in ("fusion", "multimodal", "cross-modal", "joint")),
    }

    return QueryAnalysis(
        query=query, task=task, task_confidence=confidence,
        matched_keywords=matched, referenced_objects=objects,
        explicit_parameters=params, signals=signals,
    )
