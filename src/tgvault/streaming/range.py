"""Range parsing + chunk-aware async byte streamer."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

from ..chunker import hash_data
from ..compress import decompress_data
from ..core import TeleVault
from ..crypto import HEADER_SIZE, TAG_SIZE, decrypt_chunk
from ..models import FileMetadata

# Per-chunk overhead added by crypto.encrypt_chunk: 28B header + 16B GCM tag.
ENC_OVERHEAD = HEADER_SIZE + TAG_SIZE


@dataclass
class RangeRequest:
    start: int
    end: int  # inclusive
    total: int

    @property
    def length(self) -> int:
        return self.end - self.start + 1

    @property
    def content_range(self) -> str:
        return f"bytes {self.start}-{self.end}/{self.total}"


def parse_range(range_header: str | None, total_size: int) -> RangeRequest | None:
    """Parse a single HTTP `Range: bytes=start-end` header.

    Returns None for a full-content request; raises ValueError if unsatisfiable.
    """
    if not range_header:
        return None
    unit, _, spec = range_header.partition("=")
    if unit.strip() != "bytes" or not spec:
        return None
    # Only the first range is honoured (sufficient for media players).
    first = spec.split(",")[0].strip()
    start_s, _, end_s = first.partition("-")
    if start_s == "":
        # suffix range: last N bytes
        n = int(end_s)
        if n <= 0:
            raise ValueError("invalid suffix range")
        start = max(0, total_size - n)
        end = total_size - 1
    else:
        start = int(start_s)
        end = int(end_s) if end_s else total_size - 1
    end = min(end, total_size - 1)
    if start > end or start >= total_size:
        raise ValueError("range not satisfiable")
    return RangeRequest(start=start, end=end, total=total_size)


def _plaintext_size_known(metadata: FileMetadata) -> bool:
    """We can predict per-chunk plaintext sizes only when uncompressed."""
    return not metadata.compressed


def _plaintext_size(metadata: FileMetadata, stored_size: int) -> int:
    if metadata.encrypted:
        return stored_size - ENC_OVERHEAD
    return stored_size


async def _decode_chunk(vault: TeleVault, chunk, metadata: FileMetadata, password: str | None):
    data = await vault.telegram.download_chunk(chunk.message_id)
    if hash_data(data) != chunk.hash:
        raise ValueError(f"chunk {chunk.index} hash mismatch")
    if metadata.encrypted:
        if not password:
            raise ValueError("file is encrypted but no password provided")
        data = decrypt_chunk(data, password)
    if metadata.compressed:
        data = decompress_data(data)
    return data


async def stream_file(
    vault: TeleVault,
    metadata: FileMetadata,
    rng: RangeRequest | None,
    password: str | None = None,
) -> AsyncIterator[bytes]:
    """Yield the requested byte range (or the whole file) decrypted on the fly.

    Two strategies:
      * uncompressed files -> compute plaintext chunk boundaries and *seek*,
        downloading only the chunks overlapping the range.
      * compressed files   -> sequential decode from chunk 0, emitting only the
        bytes inside the range (correct, but no skip).
    """
    chunks = sorted(metadata.chunks, key=lambda c: c.index)
    start = rng.start if rng else 0
    end = rng.end if rng else metadata.size - 1

    if _plaintext_size_known(metadata):
        # Build cumulative plaintext offsets to locate the first chunk.
        offset = 0
        for chunk in chunks:
            psize = _plaintext_size(metadata, chunk.size)
            chunk_start = offset
            chunk_end = offset + psize - 1
            offset += psize
            if chunk_end < start:
                continue  # entirely before the range -> skip download
            if chunk_start > end:
                break  # past the range
            data = await _decode_chunk(vault, chunk, metadata, password)
            lo = max(0, start - chunk_start)
            hi = min(len(data), end - chunk_start + 1)
            if lo < hi:
                yield data[lo:hi]
        return

    # Compressed: sequential decode, slice the window out of the stream.
    pos = 0
    for chunk in chunks:
        if pos > end:
            break
        data = await _decode_chunk(vault, chunk, metadata, password)
        chunk_start = pos
        pos += len(data)
        if pos - 1 < start:
            continue
        lo = max(0, start - chunk_start)
        hi = min(len(data), end - chunk_start + 1)
        if lo < hi:
            yield data[lo:hi]
