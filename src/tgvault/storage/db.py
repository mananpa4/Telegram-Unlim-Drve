"""Database engine + session management (SQLite by default, Postgres optional)."""

from __future__ import annotations

from collections.abc import Iterator

from sqlmodel import Session, SQLModel, create_engine

from ..settings import get_settings

_engine = None


def get_engine():
    """Lazily build the SQLModel engine from settings.db_url."""
    global _engine
    if _engine is None:
        url = get_settings().db_url
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(url, echo=False, connect_args=connect_args)
    return _engine


def init_db() -> None:
    """Create all tables. Safe to call on every startup."""
    # Importing models registers them on SQLModel.metadata.
    from . import models  # noqa: F401

    SQLModel.metadata.create_all(get_engine())


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a DB session."""
    with Session(get_engine()) as session:
        yield session
