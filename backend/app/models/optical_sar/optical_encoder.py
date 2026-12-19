"""Optical modality encoder for the fusion network."""
from __future__ import annotations

from typing import Any

import numpy as np

from app.core.logging import get_logger

logger = get_logger(__name__)

try:  # pragma: no cover
    import torch
    import torch.nn as nn
    _HAVE_TORCH = True
except Exception:  # pragma: no cover
    torch = None  # type: ignore
    nn = None  # type: ignore
    _HAVE_TORCH = False


if _HAVE_TORCH:

    class OpticalEncoder(nn.Module):
        """Lightweight CNN encoder for optical/multispectral input.

        Returns a feature map at 1/8 spatial resolution with ``embed_dim``
        channels, plus the intermediate 1/4 features for the decoder.
        """

        def __init__(self, in_channels: int = 3, embed_dim: int = 128) -> None:
            super().__init__()
            self.in_channels = in_channels
            self.embed_dim = embed_dim
            self.stem = nn.Sequential(
                nn.Conv2d(in_channels, 32, 3, padding=1, bias=False),
                nn.BatchNorm2d(32), nn.ReLU(inplace=True),
                nn.Conv2d(32, 32, 3, padding=1, bias=False),
                nn.BatchNorm2d(32), nn.ReLU(inplace=True),
            )
            self.down1 = nn.Sequential(
                nn.Conv2d(32, 64, 3, stride=2, padding=1, bias=False),
                nn.BatchNorm2d(64), nn.ReLU(inplace=True),
                nn.Conv2d(64, 64, 3, padding=1, bias=False),
                nn.BatchNorm2d(64), nn.ReLU(inplace=True),
            )
            self.down2 = nn.Sequential(
                nn.Conv2d(64, embed_dim, 3, stride=2, padding=1, bias=False),
                nn.BatchNorm2d(embed_dim), nn.ReLU(inplace=True),
                nn.Conv2d(embed_dim, embed_dim, 3, padding=1, bias=False),
                nn.BatchNorm2d(embed_dim), nn.ReLU(inplace=True),
            )
            self.down3 = nn.Sequential(
                nn.Conv2d(embed_dim, embed_dim, 3, stride=2, padding=1, bias=False),
                nn.BatchNorm2d(embed_dim), nn.ReLU(inplace=True),
            )

        def forward(self, x):
            f0 = self.stem(x)
            f1 = self.down1(f0)
            f2 = self.down2(f1)
            f3 = self.down3(f2)
            return {"p1": f1, "p2": f2, "p3": f3}

else:  # pragma: no cover
    class OpticalEncoder:  # type: ignore
        def __init__(self, *_, **__):
            raise ImportError("PyTorch is required for OpticalEncoder")


def normalise_optical(arr: np.ndarray, channels: int = 3) -> np.ndarray:
    """Coerce to (C,H,W) float32 in [0,1] (already-normalised input assumed)."""
    a = np.asarray(arr, dtype=np.float32)
    if a.ndim == 2:
        a = a[None, :, :]
    if a.shape[0] != channels:
        if a.shape[0] > channels:
            a = a[:channels]
        else:
            a = np.tile(a, (int(np.ceil(channels / a.shape[0])), 1, 1))[:channels]
    return a
