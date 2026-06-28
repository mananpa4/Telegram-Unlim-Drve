"""VaultManager - multi-user pool of connected TeleVault clients.

Each (user, storage) pair maps to a TeleVault bound to the user's Telegram
session and the storage's channel. Instances are cached and reused across
requests (Telethon clients are long-lived).
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from ..config import Config
from ..core import TeleVault
from ..models import FileMetadata
from ..settings import Settings, get_settings
from ..storage.models import Storage, User
from ..telegram import TelegramConfig


class _VaultHandle:
    def __init__(self, vault: TeleVault) -> None:
        self.vault = vault
        self.lock = asyncio.Lock()
        self.connected = False


class VaultManager:
    """Owns the live TeleVault instances for all users."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._handles: dict[tuple[int, int], _VaultHandle] = {}
        self._lock = asyncio.Lock()

    def _build_config(self) -> Config:
        s = self.settings
        cfg = Config(
            chunk_size=s.chunk_size,
            compression=s.compression,
            encryption=s.encryption,
            low_resource_mode=s.low_resource,
        )
        return cfg

    def _tg_config(self, session_string: str | None) -> TelegramConfig:
        s = self.settings
        if not s.telegram_api_id or not s.telegram_api_hash:
            raise RuntimeError(
                "TELEGRAM_API_ID / TELEGRAM_API_HASH not configured. Set them in .env"
            )
        return TelegramConfig(
            api_id=s.telegram_api_id,
            api_hash=s.telegram_api_hash,
            session_string=session_string,
        )

    async def _raw_client(self, session_string: str | None) -> TeleVault:
        """A connected TeleVault with no channel bound (for account-level ops)."""
        cfg = self._build_config()
        tv = TeleVault(config=cfg, telegram_config=self._tg_config(session_string))
        await tv.connect(skip_channel=True)
        return tv

    # ---- account-level helpers (login/channel management) ----
    async def list_channels(self, session_string: str) -> list[dict]:
        tv = await self._raw_client(session_string)
        try:
            return await tv.list_channels()
        finally:
            await tv.disconnect()

    async def create_channel(self, session_string: str, name: str) -> dict:
        tv = await self._raw_client(session_string)
        try:
            channel_id = await tv.telegram.create_channel(name)
            return {"channel_id": channel_id, "name": name}
        finally:
            await tv.disconnect()

    async def test_channel(self, session_string: str, channel_id: int) -> dict:
        tv = await self._raw_client(session_string)
        try:
            return await tv.telegram.test_channel(channel_id)
        finally:
            await tv.disconnect()

    async def account_info(self, session_string: str) -> dict:
        tv = await self._raw_client(session_string)
        try:
            return await tv.get_account_info()
        finally:
            await tv.disconnect()

    # ---- per-storage vault ----
    async def get_vault(self, user: User, storage: Storage) -> TeleVault:
        """Return a connected TeleVault bound to this storage's channel."""
        key = (user.id, storage.id)  # type: ignore[arg-type]
        handle = self._handles.get(key)
        if handle is None:
            async with self._lock:
                handle = self._handles.get(key)
                if handle is None:
                    cfg = self._build_config()
                    cfg.channel_id = storage.channel_id
                    tv = TeleVault(
                        config=cfg,
                        telegram_config=self._tg_config(user.telegram_session),
                    )
                    handle = _VaultHandle(tv)
                    self._handles[key] = handle
        if not handle.connected:
            async with handle.lock:
                if not handle.connected:
                    await handle.vault.connect(skip_channel=False)
                    await handle.vault.telegram.set_channel(storage.channel_id)
                    handle.connected = True
        return handle.vault

    def lock_for(self, user_id: int, storage_id: int) -> asyncio.Lock:
        return self._handles[(user_id, storage_id)].lock

    # ---- high level operations ----
    async def upload(
        self,
        user: User,
        storage: Storage,
        local_path: str | Path,
        *,
        name: str | None = None,
        password: str | None = None,
    ) -> FileMetadata:
        vault = await self.get_vault(user, storage)
        return await vault.upload(local_path, password=password, name=name)

    async def download(
        self,
        user: User,
        storage: Storage,
        file_id_or_name: str,
        output_path: str | Path,
        *,
        password: str | None = None,
    ) -> Path:
        vault = await self.get_vault(user, storage)
        return await vault.download(file_id_or_name, output_path, password=password)

    async def get_metadata(
        self, user: User, storage: Storage, metadata_msg_id: int
    ) -> FileMetadata:
        vault = await self.get_vault(user, storage)
        return await vault.telegram.get_metadata(metadata_msg_id)

    async def list_files(self, user: User, storage: Storage) -> list[FileMetadata]:
        vault = await self.get_vault(user, storage)
        return await vault.telegram.list_files()

    async def delete(self, user: User, storage: Storage, file_id: str) -> bool:
        vault = await self.get_vault(user, storage)
        return await vault.telegram.delete_file(file_id)

    async def shutdown(self) -> None:
        for handle in list(self._handles.values()):
            try:
                await handle.vault.disconnect()
            except Exception:
                pass
        self._handles.clear()


_manager: VaultManager | None = None


def get_manager() -> VaultManager:
    global _manager
    if _manager is None:
        _manager = VaultManager()
    return _manager
