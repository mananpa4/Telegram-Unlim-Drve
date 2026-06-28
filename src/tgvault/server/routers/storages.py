"""Storage (Telegram channel) management + index revalidation."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from ...storage.models import FileEntry, Storage
from ...storage.repository import create_storage, list_storages
from ..deps import ManagerDep, SessionDep, TgUser, resolve_storage
from ..schemas import ChannelOut, StorageCreate, StorageOut

router = APIRouter(prefix="/api/storages", tags=["storages"])


@router.get("", response_model=list[StorageOut])
def list_user_storages(user: TgUser, session: SessionDep) -> list[StorageOut]:
    return [
        StorageOut(id=s.id, name=s.name, channel_id=s.channel_id, is_default=s.is_default)
        for s in list_storages(session, user.id)
    ]


@router.get("/channels", response_model=list[ChannelOut])
async def telegram_channels(user: TgUser, manager: ManagerDep) -> list[ChannelOut]:
    channels = await manager.list_channels(user.telegram_session)
    return [
        ChannelOut(
            id=c["id"], title=c.get("title"), username=c.get("username"), is_admin=c.get("is_admin")
        )
        for c in channels
    ]


@router.post("", response_model=StorageOut)
async def create_user_storage(
    body: StorageCreate, user: TgUser, manager: ManagerDep, session: SessionDep
) -> StorageOut:
    channel_id = body.channel_id
    if channel_id is None:
        created = await manager.create_channel(user.telegram_session, body.name)
        channel_id = created["channel_id"]
    else:
        info = await manager.test_channel(user.telegram_session, channel_id)
        if not info.get("accessible"):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Channel not accessible")
    storage = create_storage(
        session,
        Storage(
            user_id=user.id, name=body.name, channel_id=channel_id, is_default=body.is_default
        ),
    )
    return StorageOut(
        id=storage.id, name=storage.name, channel_id=storage.channel_id, is_default=storage.is_default
    )


@router.post("/{storage_id}/revalidate")
async def revalidate(
    storage_id: int, user: TgUser, manager: ManagerDep, session: SessionDep
) -> dict:
    """Reconcile the local index with the channel (teledrive/telegram-cloud pattern)."""
    storage = resolve_storage(session, user, storage_id)
    remote = await manager.list_files(user, storage)
    remote_by_id = {m.id: m for m in remote}

    existing = session.exec(
        select(FileEntry).where(FileEntry.storage_id == storage.id)
    ).all()
    existing_by_fileid = {e.file_id: e for e in existing}

    added = 0
    removed = 0
    # Add new
    for fid, meta in remote_by_id.items():
        if fid not in existing_by_fileid:
            session.add(
                FileEntry(
                    storage_id=storage.id,
                    file_id=meta.id,
                    metadata_msg_id=meta.message_id or 0,
                    name=meta.name,
                    size=meta.size,
                    mime_type=meta.mime_type,
                    encrypted=meta.encrypted,
                    compressed=meta.compressed,
                )
            )
            added += 1
    # Remove stale
    for fid, entry in existing_by_fileid.items():
        if fid not in remote_by_id:
            session.delete(entry)
            removed += 1
    session.commit()
    return {"added": added, "removed": removed, "total": len(remote_by_id)}
