"""Training-time image preprocessing and augmentation.

Deterministic, reproducible transforms used by the adaptation and change
detection / fusion training loops. Augmentations are explicit and seeded.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class TrainAugmentConfig:
    random_flip: bool = True
    random_rotate90: bool = True
    seed: int = 42
    normalize: bool = True
    fields: dict = field(default_factory=dict)


def set_seed(seed: int) -> None:
    """Seed python / numpy / torch for reproducible training."""
    import random

    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except Exception:
        pass


def augment_pair(img_a: np.ndarray, img_b: np.ndarray, mask: np.ndarray | None,
                 cfg: TrainAugmentConfig, rng: np.random.Generator):
    """Apply identical geometric augmentation to an image pair (and mask)."""
    # Random flip (same for both).
    if cfg.random_flip:
        if rng.random() < 0.5:
            img_a, img_b = img_a[:, ::-1], img_b[:, ::-1]
            if mask is not None:
                mask = mask[:, ::-1]
        if rng.random() < 0.5:
            img_a, img_b = img_a[::-1], img_b[::-1]
            if mask is not None:
                mask = mask[::-1]
    # Random 90-degree rotation.
    if cfg.random_rotate90:
        k = int(rng.integers(0, 4))
        if k:
            img_a = np.rot90(img_a, k, axes=(1, 2))
            img_b = np.rot90(img_b, k, axes=(1, 2))
            if mask is not None:
                mask = np.rot90(mask, k)
    return np.ascontiguousarray(img_a), np.ascontiguousarray(img_b), mask


def random_crop(arr: np.ndarray, size: int, rng: np.random.Generator) -> np.ndarray:
    h, w = arr.shape[-2:]
    if h <= size or w <= size:
        return arr
    top = int(rng.integers(0, h - size + 1))
    left = int(rng.integers(0, w - size + 1))
    return arr[..., top:top + size, left:left + size]
