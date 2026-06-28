"""Unified runtime settings for the TgVault AIO server.

Bridges environment variables / .env to a single Settings object used by the
FastAPI server, the engine and the CLI. The low-level televault `Config`
(chunking/parallelism) is derived from these values in the engine.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Process-wide configuration, populated from env / .env."""

    model_config = SettingsConfigDict(
        env_prefix="TGVAULT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Telegram (note: no TGVAULT_ prefix, they match televault's names) ---
    telegram_api_id: int | None = Field(default=None, alias="TELEGRAM_API_ID")
    telegram_api_hash: str | None = Field(default=None, alias="TELEGRAM_API_HASH")
    telegram_session: str | None = Field(default=None, alias="TELEGRAM_SESSION")

    # --- Server ---
    host: str = "0.0.0.0"
    port: int = 8000
    secret: str = "change-me-to-a-long-random-string"
    token_ttl: int = 10080  # minutes (7 days)

    # --- Database (index) ---
    db_url: str = "sqlite:///tgvault.db"

    # --- Storage defaults ---
    chunk_mb: int = 256
    encryption: bool = True
    compression: bool = True
    low_resource: bool = False

    @property
    def chunk_size(self) -> int:
        return self.chunk_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()  # type: ignore[call-arg]
