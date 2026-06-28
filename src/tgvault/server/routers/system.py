"""System/health endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from ... import __merged_from__, __version__
from ...settings import get_settings

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/info")
def info() -> dict:
    s = get_settings()
    return {
        "name": "TgVault AIO",
        "version": __version__,
        "merged_from": list(__merged_from__),
        "telegram_configured": bool(s.telegram_api_id and s.telegram_api_hash),
        "features": ["multi-user", "sharing", "streaming", "encryption", "mounts"],
    }
