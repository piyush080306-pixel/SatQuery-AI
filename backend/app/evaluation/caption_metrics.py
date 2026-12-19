"""Captioning evaluation metrics (BLEU / METEOR / CIDEr).

Uses the reference implementations when available (``nltk`` for BLEU/METEOR,
``pycocoevalcap`` for CIDEr). When a metric library is not installed the metric
is reported as *unavailable* rather than approximated — fabricated benchmark
numbers are explicitly forbidden by the project rules.
"""
from __future__ import annotations

from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)


def bleu(references: list[list[str]], hypotheses: list[str], max_n: int = 4) -> float | None:
    try:
        from nltk.translate.bleu_score import SmoothingFunction, corpus_bleu

        refs = [[r.split() for r in ref] for ref in references]
        hyps = [h.split() for h in hypotheses]
        weights = tuple([1.0 / max_n] * max_n)
        return round(corpus_bleu(refs, hyps, weights=weights,
                                 smoothing_function=SmoothingFunction().method1), 6)
    except Exception as exc:
        logger.info("bleu_unavailable", error=str(exc))
        return None


def meteor(references: list[list[str]], hypotheses: list[str]) -> float | None:
    try:
        from nltk.translate.meteor_score import meteor_score

        scores = [meteor_score([r.split() for r in ref], h.split())
                  for ref, h in zip(references, hypotheses)]
        return round(sum(scores) / len(scores), 6) if scores else None
    except Exception as exc:
        logger.info("meteor_unavailable", error=str(exc))
        return None


def cider(references: list[list[str]], hypotheses: list[str]) -> float | None:
    try:  # pragma: no cover - heavy optional dependency
        from pycocoevalcap.cider.cider import Cider

        gts = {i: ref for i, ref in enumerate(references)}
        res = {i: [h] for i, h in enumerate(hypotheses)}
        score, _ = Cider().compute_score(gts, res)
        return round(float(score), 6)
    except Exception as exc:
        logger.info("cider_unavailable", error=str(exc))
        return None


def caption_metrics(references: list[list[str]], hypotheses: list[str]) -> dict[str, Any]:
    return {
        "bleu_4": bleu(references, hypotheses),
        "meteor": meteor(references, hypotheses),
        "cider": cider(references, hypotheses),
        "num_samples": len(hypotheses),
    }
