"""FastAPI dependencies: DB session, current user, manager, storage resolution."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlmodel import Session

from ..engine import VaultManager, get_manager
from ..storage import get_session
from ..storage.models import Storage, User
from ..storage.repository import get_storage, get_user
from .security import decode_token

SessionDep = Annotated[Session, Depends(get_session)]


def get_vault_manager() -> VaultManager:
    return get_manager()


ManagerDep = Annotated[VaultManager, Depends(get_vault_manager)]


def _extract_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return token


def get_current_user(
    session: SessionDep,
    authorization: Annotated[str | None, Header()] = None,
) -> User:
    token = _extract_bearer(authorization)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    payload = decode_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = get_user(session, int(payload["sub"]))
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_telegram(user: CurrentUser) -> User:
    if not user.telegram_session:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Telegram account not linked. Complete Telegram login first.",
        )
    return user


TgUser = Annotated[User, Depends(require_telegram)]


def resolve_storage(session: Session, user: User, storage_id: int) -> Storage:
    st = get_storage(session, user.id, storage_id)  # type: ignore[arg-type]
    if not st:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Storage not found")
    return st
