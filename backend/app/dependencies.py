"""FastAPI dependency providers.

Centralises request-scoped dependencies so route modules stay thin:

* ``get_db_session`` — a SQLAlchemy session per request.
* ``get_current_user`` — resolves the JWT bearer token to a user row. In
  ``ALLOW_ANONYMOUS`` mode (the default single-tenant console) requests without
  a token resolve to the shared ``anonymous`` principal.
* ``require_user`` — strict variant that rejects anonymous access.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import AuthenticationError
from app.core.logging import get_logger
from app.core.security import ANONYMOUS_USER_ID, ANONYMOUS_USERNAME, decode_access_token
from app.database import models
from app.database.database import get_db

logger = get_logger(__name__)


def get_db_session() -> Session:
    """Yield a request-scoped database session."""
    yield from get_db()  # type: ignore[misc]


DbSession = Annotated[Session, Depends(get_db_session)]


def _resolve_user(db: Session, subject: str) -> models.User | None:
    user = db.get(models.User, subject)
    if user is not None:
        return user
    return db.query(models.User).filter(models.User.username == subject).first()


def get_current_user(
    db: DbSession,
    authorization: Annotated[str | None, Header()] = None,
) -> models.User | None:
    """Return the authenticated user, or ``None`` for anonymous access."""
    if not authorization:
        if settings.ALLOW_ANONYMOUS:
            return None
        raise AuthenticationError("Authorization header is required.")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise AuthenticationError("Expected an 'Authorization: Bearer <token>' header.")

    payload = decode_access_token(token)
    subject = str(payload.get("sub") or "")
    if not subject:
        raise AuthenticationError("Access token has no subject.")

    user = _resolve_user(db, subject)
    if user is None:
        if settings.ALLOW_ANONYMOUS:
            return None
        raise AuthenticationError("The token subject does not correspond to a user.")
    if not user.is_active:
        raise AuthenticationError("User account is disabled.")
    return user


CurrentUser = Annotated[models.User | None, Depends(get_current_user)]


def require_user(user: CurrentUser) -> models.User:
    """Strict dependency: reject when no authenticated user is present."""
    if user is None:
        raise AuthenticationError("Authentication is required for this operation.")
    return user


RequiredUser = Annotated[models.User, Depends(require_user)]


def get_current_user_id(user: CurrentUser) -> str | None:
    """Return the user id, or ``None`` when anonymous."""
    return user.id if user is not None else None


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


ANONYMOUS_ID = ANONYMOUS_USER_ID
ANONYMOUS_NAME = ANONYMOUS_USERNAME
