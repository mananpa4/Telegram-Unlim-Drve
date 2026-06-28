"""Shareable links: authed management + public (no-login) download/stream."""

from __future__ import annotations

import mimetypes
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from ...storage import repository as repo
from ...storage.models import Share, Storage
from ...streaming import parse_range, stream_file
from ..deps import ManagerDep, SessionDep, TgUser
from ..schemas import ShareCreate, ShareOut
from ..security import hash_password, verify_password

# --- authed management ---
router = APIRouter(prefix="/api/shares", tags=["shares"])
# --- public access (no auth) ---
public_router = APIRouter(prefix="/api/shares", tags=["shares-public"])


def _share_out(share: Share, base_url: str) -> ShareOut:
    return ShareOut(
        token=share.token,
        url=f"{base_url}/s/{share.token}",
        file_id=share.file_id,
        expires_at=share.expires_at,
        max_downloads=share.max_downloads,
        download_count=share.download_count,
        revoked=share.revoked,
    )


@router.post("", response_model=ShareOut)
def create_share(
    body: ShareCreate, request: Request, user: TgUser, session: SessionDep
) -> ShareOut:
    entry = repo.get_file_owned(session, user.id, body.file_id)
    if not entry:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    expires_at = None
    if body.expires_in_minutes:
        expires_at = datetime.now(UTC) + timedelta(minutes=body.expires_in_minutes)
    share = repo.create_share(
        session,
        Share(
            file_id=entry.id,
            created_by=user.id,
            expires_at=expires_at,
            max_downloads=body.max_downloads,
            password_hash=hash_password(body.password) if body.password else None,
        ),
    )
    return _share_out(share, str(request.base_url).rstrip("/"))


@router.get("", response_model=list[ShareOut])
def list_my_shares(request: Request, user: TgUser, session: SessionDep) -> list[ShareOut]:
    base = str(request.base_url).rstrip("/")
    return [_share_out(s, base) for s in repo.list_shares(session, user.id)]


@router.delete("/{token}")
def revoke_share(token: str, user: TgUser, session: SessionDep) -> dict:
    share = repo.get_share(session, token)
    if not share or share.created_by != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Share not found")
    share.revoked = True
    session.add(share)
    session.commit()
    return {"revoked": True}


# ---------------- public access ----------------
def _resolve_share(session, token: str, access_password: str | None) -> Share:
    share = repo.get_share(session, token)
    if not share or not share.is_active():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Share unavailable")
    if share.password_hash:
        if not access_password or not verify_password(access_password, share.password_hash):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Share password required/invalid")
    return share


async def _open_share_vault(session, manager, share: Share):
    entry = repo.get_file(session, share.file_id)
    if not entry:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File missing")
    storage = session.get(Storage, entry.storage_id)
    if storage is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Storage missing")
    owner = repo.get_user(session, storage.user_id)
    if owner is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Owner missing")
    vault = await manager.get_vault(owner, storage)
    meta = await vault.telegram.get_metadata(entry.metadata_msg_id)
    return entry, vault, meta


@public_router.get("/{token}/info")
def share_info(token: str, session: SessionDep, password: str | None = None) -> dict:
    share = _resolve_share(session, token, password)
    entry = repo.get_file(session, share.file_id)
    return {
        "name": entry.name if entry else None,
        "size": entry.size if entry else None,
        "encrypted": entry.encrypted if entry else None,
        "mime_type": entry.mime_type if entry else None,
        "needs_password": bool(share.password_hash),
    }


@public_router.get("/{token}/download")
async def share_download(
    token: str,
    manager: ManagerDep,
    session: SessionDep,
    password: str | None = None,
    pw: str | None = None,
):
    """`password` gates the share; `pw` is the file's encryption password."""
    share = _resolve_share(session, token, password)
    entry, vault, meta = await _open_share_vault(session, manager, share)

    async def body():
        async for part in stream_file(vault, meta, None, password=pw):
            yield part

    share.download_count += 1
    session.add(share)
    session.commit()

    headers = {
        "Content-Disposition": f'attachment; filename="{entry.name}"',
        "Content-Length": str(entry.size),
    }
    return StreamingResponse(
        body(), media_type=entry.mime_type or "application/octet-stream", headers=headers
    )


@public_router.get("/{token}/stream")
async def share_stream(
    token: str,
    manager: ManagerDep,
    session: SessionDep,
    password: str | None = None,
    pw: str | None = None,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
):
    share = _resolve_share(session, token, password)
    entry, vault, meta = await _open_share_vault(session, manager, share)
    total = meta.size
    media_type = entry.mime_type or mimetypes.guess_type(entry.name)[0] or "application/octet-stream"
    try:
        rng = parse_range(range_header, total)
    except ValueError:
        raise HTTPException(
            status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
            headers={"Content-Range": f"bytes */{total}"},
        ) from None

    async def body():
        async for part in stream_file(vault, meta, rng, password=pw):
            yield part

    headers = {"Accept-Ranges": "bytes"}
    if rng is None:
        headers["Content-Length"] = str(total)
        return StreamingResponse(body(), media_type=media_type, headers=headers)
    headers["Content-Range"] = rng.content_range
    headers["Content-Length"] = str(rng.length)
    return StreamingResponse(
        body(), status_code=status.HTTP_206_PARTIAL_CONTENT, media_type=media_type, headers=headers
    )
