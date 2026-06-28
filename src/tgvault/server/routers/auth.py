"""Authentication: app accounts (JWT) + Telegram account linking."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, HTTPException, status

from ...engine import login_sessions
from ...settings import get_settings
from ...storage.models import User
from ...storage.repository import count_users, create_user, get_user_by_username
from ..deps import CurrentUser, ManagerDep, SessionDep
from ..schemas import (
    LoginRequest,
    RegisterRequest,
    TgStartRequest,
    TgStartResponse,
    TgVerifyRequest,
    TokenResponse,
)
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse)
def register(body: RegisterRequest, session: SessionDep) -> TokenResponse:
    if get_user_by_username(session, body.username):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken")
    is_admin = count_users(session) == 0  # first user is admin
    user = create_user(
        session,
        User(
            username=body.username,
            password_hash=hash_password(body.password),
            is_admin=is_admin,
        ),
    )
    return TokenResponse(access_token=create_access_token(user.id))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, session: SessionDep) -> TokenResponse:
    user = get_user_by_username(session, body.username)
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    return TokenResponse(access_token=create_access_token(user.id))


@router.get("/me")
def me(user: CurrentUser, session: SessionDep) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "is_admin": user.is_admin,
        "telegram_linked": bool(user.telegram_session),
    }


@router.post("/telegram/start", response_model=TgStartResponse)
async def telegram_start(
    body: TgStartRequest, user: CurrentUser, _: ManagerDep
) -> TgStartResponse:
    settings = get_settings()
    api_id = body.api_id or settings.telegram_api_id
    api_hash = body.api_hash or settings.telegram_api_hash
    if not api_id or not api_hash:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Missing Telegram api_id/api_hash")
    token = secrets.token_urlsafe(24)
    try:
        await login_sessions.start(token, int(api_id), api_hash, body.phone)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Telegram error: {e}") from e
    return TgStartResponse(login_token=token)


@router.post("/telegram/verify")
async def telegram_verify(body: TgVerifyRequest, user: CurrentUser, session: SessionDep) -> dict:
    try:
        session_string = await login_sessions.verify(body.login_token, body.code, body.password)
    except KeyError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(e)) from e
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Verification failed: {e}") from e

    user.telegram_session = session_string
    session.add(user)
    session.commit()
    return {"telegram_linked": True}
