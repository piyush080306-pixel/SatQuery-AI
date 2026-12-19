"""LoRA configuration for parameter-efficient VLM adaptation."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.exceptions import ModelUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LoRASettings:
    r: int = 16
    alpha: int = 32
    dropout: float = 0.05
    bias: str = "none"
    task_type: str = "CAUSAL_LM"
    target_modules: list[str] = field(default_factory=lambda: ["q_proj", "v_proj", "k_proj", "o_proj"])

    def to_dict(self) -> dict[str, Any]:
        return {
            "r": self.r, "lora_alpha": self.alpha, "lora_dropout": self.dropout,
            "bias": self.bias, "task_type": self.task_type,
            "target_modules": self.target_modules,
        }


def build_lora_config(settings: LoRASettings | None = None):
    """Return a PEFT ``LoraConfig`` (requires ``peft``)."""
    settings = settings or LoRASettings()
    try:
        from peft import LoraConfig
    except Exception as exc:  # pragma: no cover
        raise ModelUnavailableError(f"peft is required for LoRA adaptation ({exc})") from exc
    return LoraConfig(
        r=settings.r,
        lora_alpha=settings.alpha,
        lora_dropout=settings.dropout,
        bias=settings.bias,
        task_type=settings.task_type,
        target_modules=settings.target_modules,
    )


def attach_lora(model, settings: LoRASettings | None = None):
    """Wrap ``model`` with LoRA adapters and return the PEFT model."""
    try:
        from peft import get_peft_model
    except Exception as exc:  # pragma: no cover
        raise ModelUnavailableError(f"peft is required for LoRA adaptation ({exc})") from exc
    peft_model = get_peft_model(model, build_lora_config(settings))
    trainable = sum(p.numel() for p in peft_model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in peft_model.parameters())
    logger.info("lora_attached", trainable=trainable, total=total,
                trainable_pct=round(100 * trainable / max(total, 1), 4))
    return peft_model
