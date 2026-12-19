"""Domain exceptions and structured error responses.

Every failure path in the backend raises a subclass of :class:`SatQueryError`
so the API layer can translate it into a consistent JSON error envelope.
"""
from __future__ import annotations

from typing import Any

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class SatQueryError(Exception):
    """Base class for all domain errors."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "internal_error"

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details

    def to_payload(self) -> dict[str, Any]:
        return {
            "error": {
                "code": self.error_code,
                "message": self.message,
                "details": self.details,
            }
        }


class NotFoundError(SatQueryError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "not_found"


class ValidationError(SatQueryError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code = "validation_error"


class UnsupportedFormatError(ValidationError):
    error_code = "unsupported_format"


class ImageTooLargeError(ValidationError):
    error_code = "image_too_large"


class CorruptImageError(ValidationError):
    error_code = "corrupt_image"


class IncompatibleImagesError(ValidationError):
    error_code = "incompatible_images"


class AuthenticationError(SatQueryError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "authentication_error"


class PermissionDeniedError(SatQueryError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "permission_denied"


class ModelUnavailableError(SatQueryError):
    """Raised when a requested specialist model is not installed/trained."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "model_unavailable"


class InferenceError(SatQueryError):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code = "inference_error"


class DependencyUnavailableError(SatQueryError):
    """A required external dependency (Redis, DB, GPU) is unavailable."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "dependency_unavailable"


class UnsupportedTaskError(SatQueryError):
    status_code = status.HTTP_400_BAD_REQUEST
    error_code = "unsupported_task"


# --------------------------------------------------------------------------- #
# FastAPI exception handlers
# --------------------------------------------------------------------------- #

async def satquery_exception_handler(_: Request, exc: SatQueryError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content=exc.to_payload())


async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": "request_validation_error",
                "message": "Request payload failed validation.",
                "details": exc.errors(),
            }
        },
    )


async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "internal_error",
                "message": "An unexpected internal error occurred.",
                "details": str(exc) if __debug__ else None,
            }
        },
    )
