"""Unified `tgvault` CLI: server, desktop, mounts.

The original power-user CLI (upload/download/backup/snapshot/...) stays available
as `tvt` (tgvault.cli:main). This entrypoint adds the AIO server & desktop.
"""

from __future__ import annotations

import asyncio

import click

from . import __version__


@click.group()
@click.version_option(version=__version__, prog_name="tgvault")
def main() -> None:
    """TgVault AIO — unlimited Telegram storage (server + desktop + mounts)."""


@main.command()
@click.option("--host", default=None, help="Bind host (default from settings).")
@click.option("--port", default=None, type=int, help="Bind port (default 8000).")
@click.option("--reload", is_flag=True, help="Auto-reload (development).")
def serve(host: str | None, port: int | None, reload: bool) -> None:
    """Run the FastAPI server + Web UI."""
    import uvicorn

    from .settings import get_settings

    s = get_settings()
    host = host or s.host
    port = port or s.port
    click.echo(f"⚡ TgVault AIO server on http://{host}:{port}  (docs: /docs)")
    if reload:
        uvicorn.run("tgvault.server.app:create_app", host=host, port=port, factory=True, reload=True)
    else:
        from .server import create_app

        uvicorn.run(create_app(), host=host, port=port)


@main.command()
@click.option("--port", default=None, type=int, help="Local server port.")
def desktop(port: int | None) -> None:
    """Launch the native desktop window (pywebview) wrapping the local server."""
    import threading
    import time

    import uvicorn

    from .server import create_app
    from .settings import get_settings

    try:
        import webview  # type: ignore
    except ImportError:
        raise SystemExit("pywebview not installed. Run: pip install 'tgvault-aio[desktop]'") from None

    s = get_settings()
    port = port or s.port

    def run_server() -> None:
        uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="warning")

    t = threading.Thread(target=run_server, daemon=True)
    t.start()
    time.sleep(1.5)  # give the server a moment to come up
    webview.create_window("TgVault AIO", f"http://127.0.0.1:{port}", width=1200, height=800)
    webview.start()


@main.command()
@click.argument("mount_point")
@click.option("--channel-id", "-c", type=int, required=True, help="Telegram channel id.")
@click.option("--password", "-p", default=None, help="Decryption password.")
@click.option("--read-only", is_flag=True, help="Mount read-only.")
def mount(mount_point: str, channel_id: int, password: str | None, read_only: bool) -> None:
    """Mount a storage channel as a FUSE filesystem (rclone/Explorer friendly)."""
    from .config import Config
    from .fuse import mount_vault
    from .settings import get_settings
    from .telegram import TelegramConfig

    s = get_settings()
    cfg = Config(channel_id=channel_id, chunk_size=s.chunk_size, encryption=s.encryption)
    tg = TelegramConfig(
        api_id=s.telegram_api_id, api_hash=s.telegram_api_hash, session_string=s.telegram_session
    )
    mount_vault(
        mount_point, config=cfg, telegram_config=tg, password=password, read_only=read_only
    )


@main.command()
@click.option("--host", default="0.0.0.0")
@click.option("--port", default=8080, type=int)
@click.option("--channel-id", "-c", type=int, required=True, help="Telegram channel id.")
@click.option("--password", "-p", default=None, help="Decryption password.")
@click.option("--read-only", is_flag=True)
def webdav(host: str, port: int, channel_id: int, password: str | None, read_only: bool) -> None:
    """Expose a storage channel over WebDAV (works as an rclone backend)."""
    from .config import Config
    from .settings import get_settings
    from .telegram import TelegramConfig
    from .webdav import run_webdav_server

    s = get_settings()
    cfg = Config(channel_id=channel_id, chunk_size=s.chunk_size, encryption=s.encryption)
    tg = TelegramConfig(
        api_id=s.telegram_api_id, api_hash=s.telegram_api_hash, session_string=s.telegram_session
    )
    click.echo(f"📂 WebDAV on http://{host}:{port}  (rclone: serve over webdav)")
    asyncio.run(
        run_webdav_server(
            host=host, port=port, config=cfg, telegram_config=tg,
            password=password, read_only=read_only,
        )
    )


@main.command()
def info() -> None:
    """Show version and which projects were merged."""
    from . import __merged_from__

    click.echo(f"TgVault AIO v{__version__}")
    click.echo("Merged from: " + ", ".join(__merged_from__))


if __name__ == "__main__":
    main()
