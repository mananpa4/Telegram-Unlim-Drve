"""Smoke tests for the AIO layers that don't need a network / Telegram."""

from datetime import datetime, timedelta, timezone

import pytest

from tgvault.streaming.range import ENC_OVERHEAD, parse_range


def test_parse_range_full():
    assert parse_range(None, 1000) is None


def test_parse_range_basic():
    r = parse_range("bytes=0-499", 1000)
    assert (r.start, r.end, r.length) == (0, 499, 500)
    assert r.content_range == "bytes 0-499/1000"


def test_parse_range_open_ended():
    r = parse_range("bytes=500-", 1000)
    assert (r.start, r.end) == (500, 999)


def test_parse_range_suffix():
    r = parse_range("bytes=-200", 1000)
    assert (r.start, r.end) == (800, 999)


def test_parse_range_clamps_end():
    r = parse_range("bytes=0-99999", 1000)
    assert r.end == 999


def test_parse_range_unsatisfiable():
    with pytest.raises(ValueError):
        parse_range("bytes=2000-3000", 1000)


def test_enc_overhead_value():
    # 28-byte header + 16-byte GCM tag.
    assert ENC_OVERHEAD == 44


def test_security_roundtrip():
    from tgvault.server.security import (
        create_access_token,
        decode_token,
        hash_password,
        verify_password,
    )

    h = hash_password("s3cret")
    assert verify_password("s3cret", h)
    assert not verify_password("wrong", h)

    tok = create_access_token(42)
    payload = decode_token(tok)
    assert payload and payload["sub"] == "42"


def test_share_is_active():
    from tgvault.storage.models import Share

    active = Share(file_id="f", created_by=1)
    assert active.is_active()

    revoked = Share(file_id="f", created_by=1, revoked=True)
    assert not revoked.is_active()

    expired = Share(
        file_id="f",
        created_by=1,
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    assert not expired.is_active()

    capped = Share(file_id="f", created_by=1, max_downloads=2, download_count=2)
    assert not capped.is_active()


def test_app_factory_builds():
    """The FastAPI app should construct and expose OpenAPI without a DB/network."""
    from tgvault.server import create_app

    app = create_app()
    paths = app.openapi()["paths"]
    assert "/api/system/health" in paths
    assert "/api/auth/login" in paths
    assert any("/stream" in p for p in paths)
