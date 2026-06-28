"""Pydantic request/response schemas for the REST API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


# ---- auth ----
class RegisterRequest(BaseModel):
    username: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TgStartRequest(BaseModel):
    api_id: int
    api_hash: str
    phone: str


class TgStartResponse(BaseModel):
    login_token: str


class TgVerifyRequest(BaseModel):
    login_token: str
    code: str
    password: str | None = None  # 2FA


# ---- storages ----
class StorageCreate(BaseModel):
    name: str
    channel_id: int | None = None  # None -> create a new private channel
    is_default: bool = False


class StorageOut(BaseModel):
    id: int
    name: str
    channel_id: int
    is_default: bool


class ChannelOut(BaseModel):
    id: int
    title: str | None = None
    username: str | None = None
    is_admin: bool | None = None


# ---- files / folders ----
class FileOut(BaseModel):
    id: str
    name: str
    size: int
    mime_type: str | None
    encrypted: bool
    folder_id: int | None
    created_at: datetime


class FolderCreate(BaseModel):
    name: str
    parent_id: int | None = None


class FolderOut(BaseModel):
    id: int
    name: str
    path: str
    parent_id: int | None


# ---- shares ----
class ShareCreate(BaseModel):
    file_id: str
    expires_in_minutes: int | None = None
    max_downloads: int | None = None
    password: str | None = None


class ShareOut(BaseModel):
    token: str
    url: str
    file_id: str
    expires_at: datetime | None
    max_downloads: int | None
    download_count: int
    revoked: bool
