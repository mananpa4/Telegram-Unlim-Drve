"""Thin CRUD helpers over the index tables.

Kept deliberately small; FastAPI routers compose these with the engine.
"""

from __future__ import annotations

from sqlmodel import Session, select

from .models import FileEntry, Folder, Share, Storage, User


# ---- Users ----
def get_user_by_username(session: Session, username: str) -> User | None:
    return session.exec(select(User).where(User.username == username)).first()


def get_user(session: Session, user_id: int) -> User | None:
    return session.get(User, user_id)


def create_user(session: Session, user: User) -> User:
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def count_users(session: Session) -> int:
    return len(session.exec(select(User.id)).all())


# ---- Storages ----
def list_storages(session: Session, user_id: int) -> list[Storage]:
    return list(session.exec(select(Storage).where(Storage.user_id == user_id)).all())


def get_storage(session: Session, user_id: int, storage_id: int) -> Storage | None:
    st = session.get(Storage, storage_id)
    if st and st.user_id == user_id:
        return st
    return None


def get_default_storage(session: Session, user_id: int) -> Storage | None:
    st = session.exec(
        select(Storage).where(Storage.user_id == user_id, Storage.is_default == True)  # noqa: E712
    ).first()
    if st:
        return st
    return session.exec(select(Storage).where(Storage.user_id == user_id)).first()


def create_storage(session: Session, storage: Storage) -> Storage:
    session.add(storage)
    session.commit()
    session.refresh(storage)
    return storage


# ---- Folders ----
def list_folders(session: Session, storage_id: int, parent_id: int | None) -> list[Folder]:
    stmt = select(Folder).where(Folder.storage_id == storage_id, Folder.parent_id == parent_id)
    return list(session.exec(stmt).all())


def create_folder(session: Session, folder: Folder) -> Folder:
    session.add(folder)
    session.commit()
    session.refresh(folder)
    return folder


# ---- Files ----
def list_files(
    session: Session, storage_id: int, folder_id: int | None = None
) -> list[FileEntry]:
    stmt = select(FileEntry).where(FileEntry.storage_id == storage_id)
    if folder_id is not None:
        stmt = stmt.where(FileEntry.folder_id == folder_id)
    return list(session.exec(stmt).all())


def search_files(session: Session, storage_id: int, query: str) -> list[FileEntry]:
    stmt = select(FileEntry).where(
        FileEntry.storage_id == storage_id,
        FileEntry.name.contains(query),  # type: ignore[attr-defined]
    )
    return list(session.exec(stmt).all())


def get_file(session: Session, file_pk: str) -> FileEntry | None:
    return session.get(FileEntry, file_pk)


def get_file_owned(session: Session, user_id: int, file_pk: str) -> FileEntry | None:
    fe = session.get(FileEntry, file_pk)
    if not fe:
        return None
    st = session.get(Storage, fe.storage_id)
    if st and st.user_id == user_id:
        return fe
    return None


def upsert_file(session: Session, entry: FileEntry) -> FileEntry:
    session.add(entry)
    session.commit()
    session.refresh(entry)
    return entry


def delete_file(session: Session, entry: FileEntry) -> None:
    session.delete(entry)
    session.commit()


# ---- Shares ----
def get_share(session: Session, token: str) -> Share | None:
    return session.get(Share, token)


def create_share(session: Session, share: Share) -> Share:
    session.add(share)
    session.commit()
    session.refresh(share)
    return share


def list_shares(session: Session, user_id: int) -> list[Share]:
    return list(session.exec(select(Share).where(Share.created_by == user_id)).all())
