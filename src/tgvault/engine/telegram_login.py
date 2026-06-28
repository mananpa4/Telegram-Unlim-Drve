"""Server-side Telegram login flow (send code -> verify code -> session string).

Mirrors the desktop apps' login UX (API id/hash + phone + OTP + optional 2FA),
but produces a Telethon StringSession we persist on the user row so the server
can act on the user's behalf for uploads/downloads/streaming.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from telethon.sessions import StringSession


@dataclass
class TelegramLogin:
    """A transient login session kept in memory between send-code and verify."""

    api_id: int
    api_hash: str
    phone: str
    client: TelegramClient
    phone_code_hash: str | None = None
    created_at: float = field(default_factory=time.time)

    async def send_code(self) -> str:
        if not self.client.is_connected():
            await self.client.connect()
        sent = await self.client.send_code_request(self.phone)
        self.phone_code_hash = sent.phone_code_hash
        return self.phone_code_hash

    async def verify(self, code: str, password: str | None = None) -> str:
        """Complete sign-in and return the StringSession."""
        try:
            await self.client.sign_in(
                phone=self.phone, code=code, phone_code_hash=self.phone_code_hash
            )
        except SessionPasswordNeededError:
            if not password:
                raise ValueError("2FA password required") from None
            await self.client.sign_in(password=password)
        session_string = self.client.session.save()
        await self.client.disconnect()
        return session_string


class _LoginStore:
    """In-memory store of pending logins keyed by an opaque token."""

    def __init__(self, ttl: float = 600.0) -> None:
        self._store: dict[str, TelegramLogin] = {}
        self._ttl = ttl
        self._lock = asyncio.Lock()

    async def start(self, token: str, api_id: int, api_hash: str, phone: str) -> str:
        self._gc()
        client = TelegramClient(StringSession(), api_id, api_hash)
        login = TelegramLogin(api_id=api_id, api_hash=api_hash, phone=phone, client=client)
        code_hash = await login.send_code()
        async with self._lock:
            self._store[token] = login
        return code_hash

    async def verify(self, token: str, code: str, password: str | None = None) -> str:
        login = self._store.get(token)
        if not login:
            raise KeyError("Login session expired or not found. Start again.")
        session_string = await login.verify(code, password)
        async with self._lock:
            self._store.pop(token, None)
        return session_string

    def _gc(self) -> None:
        now = time.time()
        expired = [k for k, v in self._store.items() if now - v.created_at > self._ttl]
        for k in expired:
            login = self._store.pop(k, None)
            if login:
                try:
                    asyncio.create_task(login.client.disconnect())  # noqa: RUF006
                except Exception:
                    pass


login_sessions = _LoginStore()
