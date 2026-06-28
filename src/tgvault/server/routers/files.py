"""File operations: upload, list, search, download, delete."""

from __future__ import annotations

import os
import tempfile
from typing import Annotated

from fastapi import APIRouter, File, Form, Header, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse

from ...storage import repository as repo
from ...storage.models import FileEntry
from ...streaming import stream_file
from ..deps import ManagerDep, SessionDep, TgUser, resolve_storage
from ..schemas import FileOut

router = APIRouter(prefix="/api/storages/{storage_id}/files", tags=["files"])


def _to_out(e: FileEntry) -> FileOut:
    return FileOut(
        id=e.id,
        name=e.name,
        size=e.size,
        mime_type=e.mime_type,
        encrypted=e.encrypted,
        folder_id=e.folder_id,
        created_at=e.created_at,
    )


@router.get("", response_model=list[FileOut])
def list_files(
    storage_id: int,
    user: TgUser,
    session: SessionDep,
    folder_id: int | None = None,
    q: str | None = None,
) -> list[FileOut]:
    storage = resolve_storage(session, user, storage_id)
    if q:
        entries = repo.search_files(session, storage.id, q)
    else:
        entries = repo.list_files(session, storage.id, folder_id)
    return [_to_out(e) for e in entries]


@router.post("", response_model=FileOut)
async def upload_file(
    storage_id: int,
    user: TgUser,
    manager: ManagerDep,
    session: SessionDep,
    file: Annotated[UploadFile, File()],
    folder_id: Annotated[int | None, Form()] = None,
    password: Annotated[str | None, Header(alias="X-Encryption-Password")] = None,
) -> FileOut:
    storage = resolve_storage(session, user, storage_id)

    # Persist upload to a temp file (televault.upload works on paths).
    suffix = os.path.splitext(file.filename or "upload")[1]
    fd, tmp_path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as out:
            while chunk := await file.read(1024 * 1024):
                out.write(chunk)
        try:
            meta = await manager.upload(
                user, storage, tmp_path, name=file.filename, password=password
            )
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"Upload failed: {e}") from e
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    entry = repo.upsert_file(
        session,
        FileEntry(
            storage_id=storage.id,
            folder_id=folder_id,
            file_id=meta.id,
            metadata_msg_id=meta.message_id or 0,
            name=meta.name,
            size=meta.size,
            mime_type=meta.mime_type or file.content_type,
            encrypted=meta.encrypted,
            compressed=meta.compressed,
        ),
    )
    return _to_out(entry)


@router.get("/{file_pk}/download")
async def download_file(
    storage_id: int,
    file_pk: str,
    user: TgUser,
    manager: ManagerDep,
    session: SessionDep,
    password: Annotated[str | None, Header(alias="X-Encryption-Password")] = None,
):
    storage = resolve_storage(session, user, storage_id)
    entry = repo.get_file(session, file_pk)
    if not entry or entry.storage_id != storage.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")

    vault = await manager.get_vault(user, storage)
    meta = await vault.telegram.get_metadata(entry.metadata_msg_id)

    async def body():
        async for part in stream_file(vault, meta, None, password=password):
            yield part

    headers = {
        "Content-Disposition": f'attachment; filename="{entry.name}"',
        "Content-Length": str(entry.size),
    }
    return StreamingResponse(
        body(), media_type=entry.mime_type or "application/octet-stream", headers=headers
    )


@router.delete("/{file_pk}")
async def delete_file(
    storage_id: int,
    file_pk: str,
    user: TgUser,
    manager: ManagerDep,
    session: SessionDep,
) -> dict:
    storage = resolve_storage(session, user, storage_id)
    entry = repo.get_file(session, file_pk)
    if not entry or entry.storage_id != storage.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    try:
        await manager.delete(user, storage, entry.file_id)
    except Exception:  # noqa: BLE001 - still drop the index row
        pass
    repo.delete_file(session, entry)
    return {"deleted": True}
