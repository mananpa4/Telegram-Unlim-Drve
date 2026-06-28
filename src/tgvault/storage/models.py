"""SQLModel tables for the TgVault index.

Schema inspired by Pentaract (users + multiple storages) and teldrive
(file/folder + share tables), adapted to televault's chunked-on-Telegram model.
"""

import uuid
from datetime import UTC, datetime

from sqlmodel import Field, Relationship, SQLModel


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _uuid() -> str:
    return uuid.uuid4().hex


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str
    is_admin: bool = Field(default=False)
    # Telethon StringSession for this user's Telegram account (their files live
    # in *their* channels). Stored server-side; protect the DB accordingly.
    telegram_session: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=_utcnow)

    storages: list["Storage"] = Relationship(back_populates="user")


class Storage(SQLModel, table=True):
    """A Telegram channel acting as a storage bucket for a user."""

    __tablename__ = "storages"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    name: str
    channel_id: int = Field(index=True)
    is_default: bool = Field(default=False)
    # Per-storage encryption password hint is NOT stored; the password is
    # supplied per-request and never persisted (zero-trust).
    created_at: datetime = Field(default_factory=_utcnow)

    user: User | None = Relationship(back_populates="storages")
    folders: list["Folder"] = Relationship(back_populates="storage")
    files: list["FileEntry"] = Relationship(back_populates="storage")


class Folder(SQLModel, table=True):
    __tablename__ = "folders"

    id: int | None = Field(default=None, primary_key=True)
    storage_id: int = Field(foreign_key="storages.id", index=True)
    parent_id: int | None = Field(default=None, foreign_key="folders.id", index=True)
    name: str
    path: str = Field(default="/", index=True)  # full virtual path, e.g. /docs/2024
    created_at: datetime = Field(default_factory=_utcnow)

    storage: Storage | None = Relationship(back_populates="folders")


class FileEntry(SQLModel, table=True):
    """Index row mirroring a televault FileMetadata stored on Telegram."""

    __tablename__ = "files"

    id: str = Field(default_factory=_uuid, primary_key=True)
    storage_id: int = Field(foreign_key="storages.id", index=True)
    folder_id: int | None = Field(default=None, foreign_key="folders.id", index=True)

    # televault identifiers
    file_id: str = Field(index=True)  # televault FileMetadata.id
    metadata_msg_id: int  # message id of metadata in the channel

    name: str = Field(index=True)
    size: int = 0
    mime_type: str | None = None
    encrypted: bool = True
    compressed: bool = False
    created_at: datetime = Field(default_factory=_utcnow)

    storage: Storage | None = Relationship(back_populates="files")
    shares: list["Share"] = Relationship(back_populates="file")


class Share(SQLModel, table=True):
    """Public, revocable share link for a file.

    Combines telegram-cloud (expiry + download cap) and Telegram-Drive
    (revocable, optional password) sharing semantics.
    """

    __tablename__ = "shares"

    token: str = Field(default_factory=_uuid, primary_key=True)
    file_id: str = Field(foreign_key="files.id", index=True)
    created_by: int = Field(foreign_key="users.id")

    expires_at: datetime | None = Field(default=None)
    max_downloads: int | None = Field(default=None)
    download_count: int = Field(default=0)
    password_hash: str | None = Field(default=None)
    revoked: bool = Field(default=False)
    created_at: datetime = Field(default_factory=_utcnow)

    file: FileEntry | None = Relationship(back_populates="shares")

    def is_active(self) -> bool:
        if self.revoked:
            return False
        if self.expires_at is not None:
            exp = self.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=UTC)
            if _utcnow() > exp:
                return False
        if self.max_downloads is not None and self.download_count >= self.max_downloads:
            return False
        return True
