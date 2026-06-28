"""HTTP range streaming endpoint + player page (authenticated)."""

from __future__ import annotations

import mimetypes
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from ...storage import repository as repo
from ...streaming import parse_range, stream_file
from ..deps import ManagerDep, SessionDep, TgUser, resolve_storage

router = APIRouter(prefix="/api/storages/{storage_id}/files", tags=["stream"])


@router.get("/{file_pk}/stream")
async def stream_endpoint(
    storage_id: int,
    file_pk: str,
    request: Request,
    user: TgUser,
    manager: ManagerDep,
    session: SessionDep,
    password: Annotated[str | None, Header(alias="X-Encryption-Password")] = None,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
):
    storage = resolve_storage(session, user, storage_id)
    entry = repo.get_file(session, file_pk)
    if not entry or entry.storage_id != storage.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")

    vault = await manager.get_vault(user, storage)
    meta = await vault.telegram.get_metadata(entry.metadata_msg_id)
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
        async for part in stream_file(vault, meta, rng, password=password):
            yield part

    base_headers = {"Accept-Ranges": "bytes"}
    if rng is None:
        base_headers["Content-Length"] = str(total)
        return StreamingResponse(body(), media_type=media_type, headers=base_headers)

    base_headers["Content-Range"] = rng.content_range
    base_headers["Content-Length"] = str(rng.length)
    return StreamingResponse(
        body(),
        status_code=status.HTTP_206_PARTIAL_CONTENT,
        media_type=media_type,
        headers=base_headers,
    )
