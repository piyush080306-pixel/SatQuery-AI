"""Authentication endpoints (JWT + bcrypt).

The console runs single-tenant by default, but full user accounts are supported
so that analyses and images can be owned by a specific user.
"""
from __future__ import annotations

from fastapi import APIRouter, status

from app.config import settings
from app.core.exceptions import AuthenticationError, ValidationError
from app.core.logging import get_logger
from app.core.security import create_access_token, hash_password, verify_password
from app.database import models
from app.database.schemas import LoginRequest, RegisterRequest, TokenResponse
from app.dependencies import CurrentUser, DbSession, RequiredUser

logger = get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=status.HTTP_201_CREATED, summary="Create a user account")
def register(payload: RegisterRequest, db: DbSession) -> dict:
    existing = db.query(models.User).filter(
        (models.User.username == payload.username) | (models.User.email == payload.email)
    ).first()
    if existing is not None:
        raise ValidationError("A user with that username or email already exists.")

    user = models.User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("user_registered", username=user.username)
    return {"id": user.id, "username": user.username, "email": user.email}


@router.post("/login", response_model=TokenResponse, summary="Obtain a JWT access token")
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = db.query(models.User).filter(models.User.username == payload.username).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AuthenticationError("Invalid username or password.")
    if not user.is_active:
        raise AuthenticationError("User account is disabled.")

    token = create_access_token(user.id, extra={"username": user.username})
    return TokenResponse(access_token=token,
                         expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)


@router.get("/me", summary="Return the authenticated principal")
def me(user: CurrentUser) -> dict:
    if user is None:
        return {"authenticated": False, "username": "anonymous"}
    return {"authenticated": True, "id": user.id, "username": user.username,
            "email": user.email}


@router.get("/me/strict", summary="Strict auth check (rejects anonymous)")
def me_strict(user: RequiredUser) -> dict:
    return {"authenticated": True, "id": user.id, "username": user.username}
