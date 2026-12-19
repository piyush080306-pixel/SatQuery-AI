"""GeoChat (or compatible remote-sensing VLM) adapter for visual question answering."""
from __future__ import annotations

from typing import Any

from app.config import settings
from app.core.logging import get_logger
from app.models.base_model import BaseRemoteSensingModel, ModelMetadata, ModelOutput
from app.models.vlm_backend import VLMBackend, transformers_available
from app.models.vqa.inference import build_vqa_prompt, parse_vqa_answer, validate_image_for_vlm

logger = get_logger(__name__)


class GeoChatVQA(BaseRemoteSensingModel):
    """Remote-sensing VQA backed by a Hugging Face vision-language model.

    The default checkpoint is ``MBZUAI/GeoChat-7B``, a remote-sensing-adapted
    VLM. It is large (7B) and, in practice, needs a GPU plus a one-time model
    download. When the checkpoint is absent the model reports UNAVAILABLE and
    the API returns an explicit, non-fabricated status.
    """

    def __init__(self) -> None:
        super().__init__(
            ModelMetadata(
                name="GeoChat-VLM",
                version="1.0-remote-sensing",
                model_type="Vision-Language (VQA)",
                supported_modalities=["OPTICAL", "MULTISPECTRAL"],
                supported_tasks=["SINGLE_IMAGE_VQA"],
                checkpoint_path=settings.VQA_MODEL_ID,
                device=settings.MODEL_DEVICE,
                description=(
                    "Remote-sensing-adapted vision-language model for visual question "
                    "answering. Runs real HF inference; requires the checkpoint locally "
                    "(or ALLOW_MODEL_DOWNLOAD) and, realistically, a GPU."
                ),
                provenance={
                    "source": "huggingface",
                    "model_id": settings.VQA_MODEL_ID,
                    "adaptation": "GeoChat RS-VLM; LoRA fine-tuning supported via scripts/train_models.py",
                    "note": "Downloaded weights are pretrained/adapted weights, not a locally trained model.",
                },
                license="See model card (research use)",
            )
        )
        self._backend: VLMBackend | None = None

    def _backend_or_create(self) -> VLMBackend:
        if self._backend is None:
            self._backend = VLMBackend(
                settings.VQA_MODEL_ID,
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
        question = inputs.get("question", "")
        image = inputs.get("image")

        valid, reason = validate_image_for_vlm(image)
        if not valid:
            return ModelOutput(
                model_name=self.name, model_version=self.metadata.version,
                task="SINGLE_IMAGE_VQA", status="FAILED",
                errors=[f"Invalid image for VQA: {reason}"],
            )

        result = self._backend_or_create().generate(image, build_vqa_prompt(question))
        parsed = parse_vqa_answer(result.text)

        warnings = list(result.warnings)
        if parsed["abstained"]:
            warnings.append("The model indicated it could not answer from the image.")

        return ModelOutput(
            model_name=self.name,
            model_version=self.metadata.version,
            task="SINGLE_IMAGE_VQA",
            status="COMPLETED",
            data={
                "answer": parsed["answer"],
                "question": question,
                "abstained": parsed["abstained"],
                "modality_expected": "OPTICAL/MULTISPECTRAL",
            },
            confidence=result.confidence,
            confidence_basis=result.confidence_basis,
            evidence=[{
                "kind": "text",
                "label": "Model answer",
                "detail": parsed["answer"][:300],
                "value": {"model_id": settings.VQA_MODEL_ID},
            }],
            warnings=warnings,
        )
