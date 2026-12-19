"""Shared vision-language backend for the VQA / captioning / grounding models.

This module wraps Hugging Face ``transformers`` to run a *remote-sensing
adapted* vision-language model. It is deliberately generic so that different
RS-VLM families can be plugged in, and deliberately honest about what it can
and cannot do:

* If ``torch``/``transformers`` are missing, or the configured checkpoint is
  not available locally and downloads are disabled, the backend reports
  unavailable. It never fabricates an answer.
* Autoregressive VLMs do not expose calibrated probabilities. This backend
  therefore returns ``confidence=None`` with an explicit basis string instead
  of inventing a number. Only when a model exposes real token logits *and* the
  caller asks for a likelihood do we compute one.

Supported call styles (auto-detected at load time):

1. ``model.chat(...)``  — used by GeoChat and similar remote-sensing VLMs.
2. ``processor`` + ``model.generate`` — generic ``image-text-to-text`` models
   (e.g. Qwen2-VL / Idefics style) loaded via ``AutoProcessor`` and
   ``AutoModelForVision2Seq``.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from app.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_TORCH_ERROR: str | None = None
try:  # pragma: no cover - environment dependent
    import torch
    _HAVE_TORCH = True
except Exception as exc:  # pragma: no cover
    torch = None  # type: ignore
    _HAVE_TORCH = False
    _TORCH_ERROR = str(exc)

_TRANSFORMERS_ERROR: str | None = None
try:  # pragma: no cover
    import transformers
    from transformers import AutoModelForCausalLM, AutoProcessor, AutoTokenizer
    _HAVE_TRANSFORMERS = True
except Exception as exc:  # pragma: no cover
    transformers = None  # type: ignore
    _HAVE_TRANSFORMERS = False
    _TRANSFORMERS_ERROR = str(exc)

try:  # pragma: no cover
    from transformers import AutoModelForVision2Seq
    _HAVE_VISION2SEQ = True
except Exception:  # pragma: no cover
    AutoModelForVision2Seq = None  # type: ignore
    _HAVE_VISION2SEQ = False


@dataclass
class GenerationResult:
    text: str
    confidence: float | None
    confidence_basis: str | None
    warnings: list[str]


def transformers_available() -> tuple[bool, str | None]:
    if not _HAVE_TORCH:
        return False, f"torch is not installed ({_TORCH_ERROR})"
    if not _HAVE_TRANSFORMERS:
        return False, f"transformers is not installed ({_TRANSFORMERS_ERROR})"
    return True, None


def model_cached_locally(model_id: str, cache_dir: str | None = None) -> bool:
    """Best-effort check for a locally cached HF model without network access."""
    candidates: list[Path] = []
    root = Path(cache_dir or settings.MODEL_CACHE_DIR)
    # HF hub cache layout: models--<org>--<name>
    slug = "models--" + model_id.replace("/", "--")
    for base in (root, Path.home() / ".cache" / "huggingface" / "hub"):
        candidates.append(base / slug)
        # Also allow a plain directory named after the model.
        candidates.append(base / model_id.replace("/", "_"))
    return any(c.exists() for c in candidates)


class VLMBackend:
    """Lazily-loaded vision-language model backend."""

    def __init__(
        self,
        model_id: str,
        *,
        device: str = "auto",
        cache_dir: str | None = None,
        hf_token: str | None = None,
        allow_download: bool | None = None,
        torch_dtype: str | None = None,
    ) -> None:
        self.model_id = model_id
        self.device = device
        self.cache_dir = cache_dir or settings.MODEL_CACHE_DIR
        self.hf_token = hf_token or settings.HF_TOKEN or None
        self.allow_download = settings.ALLOW_MODEL_DOWNLOAD if allow_download is None else allow_download
        self.torch_dtype = torch_dtype
        self._model: Any = None
        self._processor: Any = None
        self._style: str | None = None
        self._lock = threading.RLock()
        self._load_error: str | None = None

    # --- Availability ------------------------------------------------------
    def check_availability(self) -> tuple[bool, str | None]:
        ok, reason = transformers_available()
        if not ok:
            return False, reason
        if not self.allow_download and not model_cached_locally(self.model_id, self.cache_dir):
            return False, (
                f"checkpoint '{self.model_id}' is not present in the local cache "
                f"({self.cache_dir}) and ALLOW_MODEL_DOWNLOAD is disabled. "
                "Run scripts/download_models.py or set ALLOW_MODEL_DOWNLOAD=true."
            )
        return True, None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    # --- Loading -----------------------------------------------------------
    def load(self) -> None:
        with self._lock:
            if self._model is not None:
                return
            ok, reason = self.check_availability()
            if not ok:
                self._load_error = reason
                from app.core.exceptions import ModelUnavailableError

                raise ModelUnavailableError(reason or "VLM unavailable.")

            dtype = self._resolve_dtype()
            common: dict[str, Any] = {"cache_dir": self.cache_dir, "trust_remote_code": True}
            if self.hf_token:
                common["token"] = self.hf_token

            errors: list[str] = []

            # Style 1: GeoChat-style causal LM with a custom .chat() method.
            try:
                tokenizer = AutoTokenizer.from_pretrained(self.model_id, **common)
                model = AutoModelForCausalLM.from_pretrained(
                    self.model_id, torch_dtype=dtype, **common
                )
                model.to(self.device).eval()
                if hasattr(model, "chat"):
                    self._model, self._processor, self._style = model, tokenizer, "chat"
                    logger.info("vlm_loaded", model=self.model_id, style="chat", device=self.device)
                    return
                # Causal LM without chat() cannot do image conditioning reliably.
                errors.append("loaded as causal LM but exposes no chat() interface")
            except Exception as exc:
                errors.append(f"causal-LM path failed: {exc}")

            # Style 2: generic image-text-to-text.
            if _HAVE_VISION2SEQ:
                try:
                    processor = AutoProcessor.from_pretrained(self.model_id, **common)
                    model = AutoModelForVision2Seq.from_pretrained(
                        self.model_id, torch_dtype=dtype, **common
                    )
                    model.to(self.device).eval()
                    self._model, self._processor, self._style = model, processor, "generate"
                    logger.info("vlm_loaded", model=self.model_id, style="generate", device=self.device)
                    return
                except Exception as exc:
                    errors.append(f"vision2seq path failed: {exc}")

            self._load_error = "; ".join(errors) or "no compatible loading path"
            from app.core.exceptions import ModelUnavailableError

            raise ModelUnavailableError(
                f"Could not load VLM '{self.model_id}': {self._load_error}"
            )

    def _resolve_dtype(self):
        if self.torch_dtype:
            return getattr(torch, self.torch_dtype)
        if self.device.startswith("cuda"):
            return torch.float16
        return torch.float32

    def unload(self) -> None:
        with self._lock:
            self._model = None
            self._processor = None
            self._style = None
            if _HAVE_TORCH:
                try:
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                except Exception:
                    pass

    # --- Inference ---------------------------------------------------------
    def generate(self, image_rgb: np.ndarray, prompt: str,
                 max_new_tokens: int = 256, temperature: float = 0.0) -> GenerationResult:
        """Run the VLM. ``image_rgb`` is uint8 (H,W,3)."""
        self.load()
        warnings: list[str] = []
        with self._lock:
            if self._style == "chat":
                text = self._generate_chat(image_rgb, prompt, max_new_tokens, temperature)
            elif self._style == "generate":
                text = self._generate_processor(image_rgb, prompt, max_new_tokens, temperature)
            else:  # pragma: no cover
                raise RuntimeError("VLM backend has no usable inference style.")

        warnings.append(
            "Autoregressive VLM output; calibrated confidence is not exposed by this "
            "model, so confidence is reported as null."
        )
        return GenerationResult(text=text.strip(), confidence=None,
                                confidence_basis="not available for autoregressive generation",
                                warnings=warnings)

    def _generate_chat(self, image_rgb: np.ndarray, prompt: str,
                       max_new_tokens: int, temperature: float) -> str:
        # GeoChat-style API: model.chat(tokenizer, image, query)
        try:
            out = self._model.chat(
                self._processor, image_rgb, prompt,
                generation_config={"max_new_tokens": max_new_tokens, "do_sample": temperature > 0},
            )
            return out if isinstance(out, str) else str(out)
        except TypeError:
            # Fallback signature: chat(image, prompt)
            out = self._model.chat(image_rgb, prompt)
            return out if isinstance(out, str) else str(out)

    def _generate_processor(self, image_rgb: np.ndarray, prompt: str,
                            max_new_tokens: int, temperature: float) -> str:
        from PIL import Image

        image = Image.fromarray(image_rgb)
        messages = [{
            "role": "user",
            "content": [{"type": "image"}, {"type": "text", "text": prompt}],
        }]
        text_prompt = self._processor.apply_chat_template(messages, add_generation_prompt=True)
        inputs = self._processor(text=text_prompt, images=[image], return_tensors="pt")
        inputs = {k: v.to(self.device) if hasattr(v, "to") else v for k, v in inputs.items()}
        with torch.inference_mode():
            generated = self._model.generate(
                **inputs, max_new_tokens=max_new_tokens,
                do_sample=temperature > 0, temperature=max(temperature, 1e-5),
            )
        trimmed = generated[:, inputs["input_ids"].shape[1]:]
        return self._processor.batch_decode(trimmed, skip_special_tokens=True)[0]
