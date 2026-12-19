"""Text-guided grounding model (VLM-backed, GeoChat-style region tokens)."""
from __future__ import annotations

from typing import Any

from app.config import settings
from app.core.logging import get_logger
from app.models.base_model import BaseRemoteSensingModel, ModelMetadata, ModelOutput
from app.models.grounding.inference import build_grounding_prompt, parse_grounding_output
from app.models.vlm_backend import VLMBackend, transformers_available
from app.models.vqa.inference import validate_image_for_vlm

logger = get_logger(__name__)


class GeoGroundingModel(BaseRemoteSensingModel):
    """Locates objects from a natural-language query.

    Returns pixel-space bounding boxes. Geographic coordinates are only
    produced by the service layer when the raster is georeferenced, and are
    always labelled as such.
    """

    def __init__(self) -> None:
        super().__init__(
            ModelMetadata(
                name="GeoChat-Grounding",
                version="1.0-grounding",
                model_type="Grounding (VLM)",
                supported_modalities=["OPTICAL", "MULTISPECTRAL"],
                supported_tasks=["TEXT_GROUNDED_DETECTION"],
                checkpoint_path=settings.GROUNDING_MODEL_ID,
                device=settings.MODEL_DEVICE,
                description=(
                    "Text-guided grounding model returning pixel-space bounding boxes. "
                    "Detection scores are reported only when the model emits them."
                ),
                provenance={
                    "source": "huggingface",
                    "model_id": settings.GROUNDING_MODEL_ID,
                    "coordinate_space": "pixel",
                },
                license="See model card",
            )
        )
        self._backend: VLMBackend | None = None

    def _backend_or_create(self) -> VLMBackend:
        if self._backend is None:
            self._backend = VLMBackend(
                settings.GROUNDING_MODEL_ID,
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
        query = inputs.get("query", "")
        height = int(inputs.get("height") or (image.shape[0] if image is not None else 0))
        width = int(inputs.get("width") or (image.shape[1] if image is not None else 0))

        valid, reason = validate_image_for_vlm(image)
        if not valid:
            return ModelOutput(
                model_name=self.name, model_version=self.metadata.version,
                task="TEXT_GROUNDED_DETECTION", status="FAILED",
                errors=[f"Invalid image for grounding: {reason}"],
            )

        result = self._backend_or_create().generate(
            image, build_grounding_prompt(query), max_new_tokens=192
        )
        detections, not_found = parse_grounding_output(result.text, width, height)

        warnings = list(result.warnings)
        if not_found:
            warnings.append(f"The model reported '{query}' as not present in the image.")
        elif not detections:
            warnings.append(
                "The model produced no parseable bounding boxes; no regions are reported."
            )
        warnings.append(
            "Coordinates are in image pixel space; geographic conversion requires a "
            "valid CRS transform and is not asserted here."
        )

        scores = [d["score"] for d in detections if d.get("score") is not None]
        confidence = round(sum(scores) / len(scores), 4) if scores else None
        basis = "mean detection score" if scores else "model emitted no detection scores"

        evidence = [
            {
                "kind": "bbox",
                "label": f"{d['label']}",
                "detail": (
                    f"x:{d['box']['x_min']:.0f} y:{d['box']['y_min']:.0f} "
                    f"w:{d['box']['width']:.0f} h:{d['box']['height']:.0f}"
                    + (f" · score {d['score']:.2f}" if d.get("score") is not None else "")
                ),
                "value": d,
            }
            for d in detections
        ]

        return ModelOutput(
            model_name=self.name,
            model_version=self.metadata.version,
            task="TEXT_GROUNDED_DETECTION",
            status="COMPLETED",
            data={
                "query": query,
                "detections": detections,
                "count": len(detections),
                "coordinate_space": "pixel",
                "not_found": not_found,
                "raw_response": result.text[:500],
            },
            confidence=confidence,
            confidence_basis=basis,
            evidence=evidence,
            warnings=warnings,
        )
