<div align="center">

# ☁️ TgVault **AIO**

**Unlimited Telegram cloud storage — All In One.**
Server + Web UI · Desktop app · Power-user CLI · FUSE/WebDAV mounts.

*An intelligent merge of the best Telegram-as-storage projects.*

</div>

---

## What is this?

TgVault AIO turns a private Telegram channel into **unlimited, encrypted cloud
storage** and exposes it every way you might want it:

- 🌐 **Self-hosted server + Web UI** — multi-user, file manager, sharing, streaming.
- 🖥️ **Desktop app** — native window (pywebview) wrapping the local server.
- ⌨️ **CLI / power-tools** — upload, download, backup, snapshots, scheduling.
- 💽 **Mounts** — FUSE and WebDAV (works as an `rclone` backend).

It is a **merge** of eight repositories, taking the best of each:

| Source project | What was integrated |
|---|---|
| **televault** | Core engine: AES-256-GCM crypto, chunking, models, Telegram (MTProto) client, FUSE, WebDAV, snapshots, GC, watcher, scheduler, TUI/CLI |
| **StreamVault** | HTTP **range** video/audio streaming with on-the-fly decryption + player |
| **telegram-cloud** | Shareable links with expiry / download caps, index revalidation |
| **Pentaract** | Multi-user + multiple "storages" model |
| **teldrive** | Client-pool / channel-manager design patterns, storage abstraction |
| **Telegram-Drive** | Desktop + Web UI inspiration, revocable shares |
| **Teledrive** | Folder/channel UX, design system |
| *OpenStorage* | ❌ discarded (not a real project) |

> **Common ground:** televault and StreamVault both speak **Telethon / MTProto**,
> so the whole thing shares a single Telegram client layer — files up to 2 GB,
> no 50 MB bot-API limit, and seekable streaming.

---

## Architecture

```
src/tgvault/
  crypto · chunker · compress · models · telegram · core   # televault engine (reused)
  fuse · webdav · snapshot · gc · watcher · schedule · cli  # televault power-tools
  settings.py            # unified env/.env config
  storage/               # SQLModel index: users, storages, folders, files, shares
  engine/                # VaultManager: multi-user pool of TeleVault clients
  streaming/             # HTTP Range -> chunk-aware decrypting streamer
  server/                # FastAPI: auth (JWT + Telegram), routers, Web UI
  extras/                # optional (IMDb lookup)
  aio_cli.py             # `tgvault` CLI: serve / desktop / mount / webdav
web/ · desktop/          # frontend + desktop shells
```

**Telegram is the source of truth** (metadata lives in channel messages, the
televault way). A local **SQLite/Postgres index** makes multi-user listing,
search and sharing fast; `revalidate` reconciles it with the channel.

---

## Quick start

### 1. Install

```bash
pip install -e ".[dev,webdav,preview]"      # core + server
# optional: pip install -e ".[fuse,desktop,postgres]"
```

### 2. Configure

```bash
cp .env.example .env
# set TELEGRAM_API_ID / TELEGRAM_API_HASH (https://my.telegram.org)
# set TGVAULT_SECRET to a long random string
```

### 3. Run the server

```bash
tgvault serve            # http://localhost:8000  (API docs at /docs)
```

Open the Web UI, create an account, **link your Telegram** (phone + code),
create a storage (a new private channel), then upload / stream / share.

### Desktop

```bash
pip install -e ".[desktop]"
tgvault desktop          # native window
```

### Power-user CLI (`tvt`)

```bash
tvt login                # interactive Telegram login
tvt upload ./movie.mkv
tvt ls
tvt download <id>
```

### Mounts (rclone friendly)

```bash
tgvault webdav -c <CHANNEL_ID> --port 8080     # then point rclone at webdav://...
tgvault mount  -c <CHANNEL_ID> /mnt/tgvault    # FUSE (Linux/macOS)
```

### Docker

```bash
docker compose up -d     # serves on :8000, data persisted in a volume
```

---

## Features

- 🔐 **Client-side AES-256-GCM** encryption (Scrypt KDF). Telegram only sees ciphertext.
- 🧩 **Parallel chunked** upload/download (256 MB chunks, 8/10 concurrency).
- 🎬 **Seekable streaming** with decryption on the fly (HTTP `Range`, `206`).
- 👥 **Multi-user**, multiple storages (channels) per user.
- 🔗 **Shareable links** — expiry, download caps, optional password, revocable.
- 📂 **FUSE / WebDAV** mounts; rclone compatible.
- 🗜️ Optional zstd compression, snapshots, GC, sync watcher, scheduling.
- 📖 Auto-generated **OpenAPI** docs at `/docs`.

---

## Verify

```bash
pytest                                   # crypto/chunker/models + AIO smoke tests
tgvault info                             # shows merged projects
tgvault serve & curl localhost:8000/api/system/health
```

End-to-end (needs Telegram creds): register → link Telegram → create storage →
upload a video → press ▶ to stream with seeking → create a share link → open it
in a private window.

## License

MIT. Credit to all upstream projects listed above.
