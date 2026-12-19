"""Remote-sensing image captioning model (VLM-backed)."""
from __future__ import annotations

from typing import Any

from app.config import settings
from app.core.logging import get_logger
from app.models.base_model import BaseRemoteSensingModel, ModelMetadata, ModelOutput
from app.models.captioning.inference import (
    DETAILED_CAPTION_PROMPT,
    LAND_COVER_PROMPT,
    SHORT_CAPTION_PROMPT,
    build_caption_payload,
    parse_land_cover,
)
from app.models.vlm_backend import VLMBackend, transformers_available
from app.models.vqa.inference import validate_image_for_vlm

logger = get_logger(__name__)


class RemoteSensingCaptioner(BaseRemoteSensingModel):
    """Generates short captions, detailed descriptions and land-cover tags."""

    def __init__(self) -> None:
        super().__init__(
            ModelMetadata(
                name="RS-Captioner",
                version="0.9-lora",
                model_type="Captioning (VLM)",
                supported_modalities=["OPTICAL", "MULTISPECTRAL"],
                supported_tasks=["IMAGE_CAPTIONING"],
                checkpoint_path=settings.CAPTION_MODEL_ID,
                device=settings.MODEL_DEVICE,
                description=(
                    "Remote-sensing image captioning model producing a short caption, a "
                    "detailed scene description and land-cover categories via real VLM "
                    "inference."
                ),
                provenance={
                    "source": "huggingface",
                    "model_id": settings.CAPTION_MODEL_ID,
                    "adaptation": "LoRA fine-tuning supported via scripts/train_models.py",
                },
                license="See model card",
            )
        )
        self._backend: VLMBackend | None = None

    def _backend_or_create(self) -> VLMBackend:
        if self._backend is None:
            self._backend = VLMBackend(
                settings.CAPTION_MODEL_ID,
                device=settings.MODEL_DEVICE,
                cache_dir=settings.MODEL_CACHE_DIR,
            )
        return self._backend

    def _check_availability(self) -> tuple[bool, str | None]:
        ok, reason = transformers_available()
        if not ok:
            return False, reason
        return self._backend_or_create().check_availability()

    def _load_impl(self) -> None:
        self._backend_or_create().load()

    def _unload_impl(self) -> None:
        if self._backend is not None:
            self._backend.unload()

    def _predict_impl(self, inputs: dict[str, Any]) -> ModelOutput:
        image = inputs.get("image")
        detailed = bool(inputs.get("detailed", True))

        valid, reason = validate_image_for_vlm(image)
        if not valid:
            return ModelOutput(
                model_name=self.name, model_version=self.metadata.version,
                task="IMAGE_CAPTIONING", status="FAILED",
                errors=[f"Invalid image for captioning: {reason}"],
            )

        backend = self._backend_or_create()
        short = backend.generate(image, SHORT_CAPTION_PROMPT, max_new_tokens=64)
        detailed_text = None
        if detailed:
            detailed_text = backend.generate(image, DETAILED_CAPTION_PROMPT, max_new_tokens=220).text
        land_cover_text = backend.generate(image, LAND_COVER_PROMPT, max_new_tokens=48).text

        categories = parse_land_cover(land_cover_text)
        payload = build_caption_payload(short.text, detailed_text, categories)

        evidence = [{
            "kind": "text",
            "label": "Short caption",
            "detail": payload["caption"],
        }]
        if categories:
            evidence.append({
                "kind": "text",
                "label": "Land-cover categories",
                "detail": ", ".join(categories),
            })

        return ModelOutput(
            model_name=self.name,
            model_version=self.metadata.version,
            task="IMAGE_CAPTIONING",
            status="COMPLETED",
            data=payload,
            confidence=None,
            confidence_basis="not available for autoregressive generation",
            evidence=evidence,
            warnings=list(short.warnings),
        )
