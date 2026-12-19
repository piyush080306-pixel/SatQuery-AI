"""Authentication and security primitives.

JWT bearer tokens + bcrypt password hashing. In ``ALLOW_ANONYMOUS`` mode
(the default single-tenant research console) requests without a token are
treated as a shared ``anonymous`` principal, while signed-in users still get
their own identity and row-level ownership checks.

Password hashing talks to the ``bcrypt`` library directly rather than through
``passlib``: ``passlib`` 1.7.4 is incompatible with ``bcrypt`` >= 4.1 (its
backend-probe uses a >72-byte secret that newer bcrypt releases reject).
"""
from __future__ import annotations

import datetime as dt
from typing import Any

import bcrypt
import jwt

from app.config import settings
from app.core.exceptions import AuthenticationError

# bcrypt only considers the first 72 bytes of the password. We truncate
# explicitly (the library now refuses longer inputs rather than silently
# wrapping), which matches the historical bcrypt behaviour.
_BCRYPT_MAX_BYTES = 72
_BCRYPT_ROUNDS = 12

ANONYMOUS_USER_ID = "00000000-0000-0000-0000-000000000000"
ANONYMOUS_USERNAME = "anonymous"


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_password_bytes(plain), hashed.encode("utf-8"))
    except Exception:
        return False


def create_access_token(subject: str, extra: dict[str, Any] | None = None) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + dt.timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
        "iss": settings.APP_NAME,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.APP_NAME,
        )
    except jwt.ExpiredSignatureError as exc:  # pragma: no cover
        raise AuthenticationError("Access token has expired.") from exc
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid access token.") from exc
