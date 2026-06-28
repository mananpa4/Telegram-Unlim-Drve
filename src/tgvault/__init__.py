"""
TgVault AIO - Unlimited Telegram cloud storage, All-In-One.

An intelligent merge of the best Telegram-as-storage projects:
- televault   -> core engine: AES-256-GCM crypto, chunking, FUSE, WebDAV, snapshots
- StreamVault -> HTTP range video streaming + player
- telegram-cloud / Pentaract / teldrive -> multi-user index, sharing, design patterns
- Telegram-Drive -> desktop / web UI inspiration

Surfaces:
- `tgvault serve`    -> FastAPI server + Web UI (multi-user, sharing, streaming)
- `tgvault desktop`  -> native desktop window (pywebview) wrapping the local server
- `tgvault mount`    -> FUSE / WebDAV mounts (rclone compatible)
- `tvt ...`          -> original power-user CLI (upload/download/backup/...)
"""

__version__ = "1.0.0"
__license__ = "MIT"

# Credit to the upstream projects merged here.
__merged_from__ = (
    "televault",
    "TELEGRAM-VIDEO-STREAMER-STREAMVAULT",
    "telegram-cloud",
    "teldrive",
    "Pentaract",
    "Telegram-Drive",
    "Teledrive",
)
