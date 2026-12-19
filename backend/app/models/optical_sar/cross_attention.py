"""Cross-attention fusion module.

Implements bidirectional multi-head cross-attention between optical and SAR
feature maps so each modality can attend to the other's evidence before the
features are combined.
"""
from __future__ import annotations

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

    class CrossAttentionBlock(nn.Module):
        """Optical<->SAR cross-attention + residual fusion."""

        def __init__(self, dim: int = 128, num_heads: int = 4, dropout: float = 0.1) -> None:
            super().__init__()
            self.opt_to_sar = nn.MultiheadAttention(dim, num_heads, dropout=dropout, batch_first=True)
            self.sar_to_opt = nn.MultiheadAttention(dim, num_heads, dropout=dropout, batch_first=True)
            self.norm_o1 = nn.LayerNorm(dim)
            self.norm_s1 = nn.LayerNorm(dim)
            self.norm_o2 = nn.LayerNorm(dim)
            self.norm_s2 = nn.LayerNorm(dim)
            self.ffn = nn.Sequential(
                nn.Linear(dim * 2, dim * 2), nn.GELU(), nn.Dropout(dropout),
                nn.Linear(dim * 2, dim * 2),
            )

        @staticmethod
        def _to_seq(x):
            # (B, C, H, W) -> (B, H*W, C)
            return x.flatten(2).transpose(1, 2)

        @staticmethod
        def _to_map(x, h: int, w: int):
            return x.transpose(1, 2).reshape(x.shape[0], x.shape[2], h, w)

        def forward(self, opt_feat, sar_feat):
            b, c, h, w = opt_feat.shape
            o = self._to_seq(opt_feat)
            s = self._to_seq(sar_feat)

            o2, _ = self.opt_to_sar(self.norm_o1(o), self.norm_s1(s), self.norm_s1(s))
            o = o + o2
            s2, _ = self.sar_to_opt(self.norm_s1(s), self.norm_o1(o), self.norm_o1(o))
            s = s + s2

            fused = torch.cat([self.norm_o2(o), self.norm_s2(s)], dim=-1)
            fused = fused + self.ffn(fused)
            return self._to_map(fused, h, w)

else:  # pragma: no cover
    class CrossAttentionBlock:  # type: ignore
        def __init__(self, *_, **__):
            raise ImportError("PyTorch is required for CrossAttentionBlock")
