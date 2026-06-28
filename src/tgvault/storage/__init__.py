"""Multi-user index layer (SQLModel).

Telegram remains the source of truth (metadata lives in channel messages, the
televault way). This DB is a fast local *index* enabling multi-user access,
folders, search and sharing without re-reading the channel on every request.
A `revalidate` operation reconciles the index against the channel.
"""

from .db import get_session, init_db
from .models import FileEntry, Folder, Share, Storage, User

__all__ = [
    "init_db",
    "get_session",
    "User",
    "Storage",
    "Folder",
    "FileEntry",
    "Share",
]
