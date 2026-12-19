"""VQA evaluation metrics.

Implements the standard *open-ended* accuracy protocol (normalised exact match
with a small set of accepted article/punctuation variants) and the
*closed-ended* accuracy protocol used by RSVQA (majority-vote over a fixed
answer set).
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

_PUNCT = re.compile(r"[^\w\s]")
_ARTICLES = re.compile(r"\b(a|an|the)\b")
_NUM_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
}


def normalise_answer(text: str) -> str:
    text = str(text).strip().lower()
    text = _PUNCT.sub(" ", text)
    text = _ARTICLES.sub(" ", text)
    for word, digit in _NUM_WORDS.items():
        text = re.sub(rf"\b{word}\b", digit, text)
    return " ".join(text.split())


def open_ended_accuracy(predictions: list[str], references: list[list[str]]) -> float:
    correct = 0
    for pred, refs in zip(predictions, references):
        p = normalise_answer(pred)
        if any(p == normalise_answer(r) for r in refs):
            correct += 1
    return round(correct / max(len(predictions), 1), 6)


def closed_ended_accuracy(predictions: list[str], references: list[str]) -> float:
    correct = sum(
        1 for p, r in zip(predictions, references)
        if normalise_answer(p) == normalise_answer(r)
    )
    return round(correct / max(len(predictions), 1), 6)


def majority_vote(answers: list[str]) -> str:
    if not answers:
        return ""
    return Counter(normalise_answer(a) for a in answers).most_common(1)[0][0]


def vqa_metrics(predictions: list[str], references: list[list[str]],
                *, closed_ended: bool = False) -> dict[str, Any]:
    if closed_ended:
        flat = [majority_vote(refs) for refs in references]
        return {"accuracy": closed_ended_accuracy(predictions, flat),
                "protocol": "closed_ended_majority_vote", "num_samples": len(predictions)}
    return {"accuracy": open_ended_accuracy(predictions, references),
            "protocol": "open_ended_normalised_exact_match", "num_samples": len(predictions)}
