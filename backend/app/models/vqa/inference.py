"""Remote-sensing VQA prompt construction and output handling."""
from __future__ import annotations

from typing import Any

import numpy as np

# The prompt explicitly instructs the model to ground its answer in the image
# and to abstain when it cannot tell. This reduces (but does not eliminate)
# hallucination; it is not a substitute for a validated model.
VQA_SYSTEM_PROMPT = (
    "You are a remote-sensing image analyst. Answer strictly from what is "
    "visible in the satellite image. If the image does not contain enough "
    "information to answer, say so explicitly. Do not speculate about "
    "locations, dates, or objects that are not visible."
)


def build_vqa_prompt(question: str) -> str:
    return f"{VQA_SYSTEM_PROMPT}\n\nQuestion: {question.strip()}\nAnswer:"


def parse_vqa_answer(text: str) -> dict[str, Any]:
    """Normalise a raw VLM answer; never invents content."""
    cleaned = " ".join(text.strip().split())
    abstained = any(
        phrase in cleaned.lower()
        for phrase in ("cannot", "can't", "unable to", "not enough information",
                       "insufficient", "no information", "unclear")
    )
    return {"answer": cleaned, "abstained": abstained}


def validate_image_for_vlm(image: np.ndarray) -> tuple[bool, str | None]:
    """Ensure the RGB array is usable by the VLM backend."""
    if image is None or not isinstance(image, np.ndarray):
        return False, "image is not a numpy array"
    if image.ndim != 3 or image.shape[2] not in (1, 3):
        return False, f"expected (H,W,3) RGB, got shape {getattr(image, 'shape', None)}"
    if min(image.shape[:2]) < 16:
        return False, "image is too small for VLM inference"
    return True, None
