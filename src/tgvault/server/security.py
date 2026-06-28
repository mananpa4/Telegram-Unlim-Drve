"""Password hashing and JWT helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import bcrypt
from jose import JWTError, jwt

from ..settings import get_settings

ALGORITHM = "HS256"


def _b(password: str) -> bytes:
    # bcrypt only uses the first 72 bytes; truncate to avoid ValueError.
    return password.encode("utf-8")[:72]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_b(password), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_b(password), hashed.encode("ascii"))
    except Exception:
        return False


def create_access_token(subject: str | int, extra: dict | None = None) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(subject),
        "iat": now,
        "exp": now + timedelta(minutes=settings.token_ttl),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret, algorithm=ALGORITHM)


def decode_token(token: str) -> dict | None:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.secret, algorithms=[ALGORITHM])
    except JWTError:
        return None
