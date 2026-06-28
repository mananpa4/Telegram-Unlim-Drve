"""Virtual folders (index-only; Telegram stores everything flat in the channel)."""

from __future__ import annotations

from fastapi import APIRouter

from ...storage import repository as repo
from ...storage.models import Folder
from ..deps import SessionDep, TgUser, resolve_storage
from ..schemas import FolderCreate, FolderOut

router = APIRouter(prefix="/api/storages/{storage_id}/folders", tags=["folders"])


def _to_out(f: Folder) -> FolderOut:
    return FolderOut(id=f.id, name=f.name, path=f.path, parent_id=f.parent_id)


@router.get("", response_model=list[FolderOut])
def list_folders(
    storage_id: int, user: TgUser, session: SessionDep, parent_id: int | None = None
) -> list[FolderOut]:
    storage = resolve_storage(session, user, storage_id)
    return [_to_out(f) for f in repo.list_folders(session, storage.id, parent_id)]


@router.post("", response_model=FolderOut)
def create_folder(
    storage_id: int, body: FolderCreate, user: TgUser, session: SessionDep
) -> FolderOut:
    storage = resolve_storage(session, user, storage_id)
    parent_path = "/"
    if body.parent_id is not None:
        parent = session.get(Folder, body.parent_id)
        if parent and parent.storage_id == storage.id:
            parent_path = parent.path
    path = (parent_path.rstrip("/") + "/" + body.name) or "/"
    folder = repo.create_folder(
        session,
        Folder(storage_id=storage.id, parent_id=body.parent_id, name=body.name, path=path),
    )
    return _to_out(folder)
