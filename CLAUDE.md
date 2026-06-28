# CLAUDE.md — TgVault AIO

> Guía permanente para Claude Code sobre este repositorio.
> **Información estable** (arquitectura, stack, comandos, convenciones).
> El estado vivo del desarrollo va en [`CLAUDE_CONTEXT.md`](./CLAUDE_CONTEXT.md).

> [!IMPORTANT]
> **Antes de realizar cualquier cambio importante, LEE primero
> [`CLAUDE_CONTEXT.md`](./CLAUDE_CONTEXT.md)** para conocer el estado actual,
> las decisiones técnicas ya tomadas, lo que está en progreso y los problemas
> conocidos. Tras completar tareas relevantes o tomar decisiones técnicas,
> **actualiza `CLAUDE_CONTEXT.md`** para mantenerlo sincronizado.

---

## 1. Qué es este proyecto

**TgVault AIO** es una herramienta "All-In-One" que convierte un canal privado de
Telegram en **almacenamiento en la nube ilimitado y cifrado**, y lo expone como:

- 🌐 **Servidor self-hosted + Web UI** (FastAPI, multiusuario, sharing, streaming)
- 🖥️ **App de escritorio** (pywebview envolviendo el servidor local; scaffold Tauri opcional)
- ⌨️ **CLI / power-tools** (`tvt`: upload/download/backup/snapshots/schedule)
- 💽 **Mounts** FUSE y WebDAV (compatible con `rclone`)

Es el resultado de un **merge inteligente** de 8 repositorios alojados en `repos/`
(que se conservan como fuente y NO forman parte del paquete). Tabla de origen:

| Origen | Stack | Qué aporta al AIO |
|---|---|---|
| **televault** | Python/Telethon | Núcleo: crypto AES-256-GCM, chunking, models, cliente Telegram, FUSE, WebDAV, snapshots, GC, watcher, scheduler, TUI/CLI |
| **StreamVault** | Python/Telethon/aiohttp | Streaming HTTP Range + reproductor (portado a FastAPI) |
| **telegram-cloud** | Python/Flask | Sharing con expiración/límite, revalidación de índice |
| **Pentaract** | Rust/Postgres | Modelo multiusuario + múltiples "storages" (replicado en SQLModel) |
| **teldrive** | Go | Patrones de pool de clientes / channel manager / storage abstracto |
| **Telegram-Drive** | Tauri/React | Inspiración Web/desktop, shares revocables |
| **Teledrive** | Node/React | UX de carpetas/canales, design system |
| **OpenStorage** | — | ❌ Descartado (repo SEO falso) |

**Idea clave:** televault y StreamVault hablan ambos **Telethon/MTProto**, así que
todo el sistema comparte una sola capa de cliente Telegram → archivos hasta 2 GB,
sin el límite de 50 MB del bot-API, y streaming con seeking.

---

## 2. Stack tecnológico

- **Lenguaje:** Python ≥ 3.11 (probado en 3.13).
- **Telegram:** [Telethon](https://docs.telethon.dev/) (MTProto, `StringSession`).
- **Servidor web/API:** FastAPI + Uvicorn (async, OpenAPI automático en `/docs`).
- **Índice/DB:** SQLModel sobre **SQLite por defecto**; **Postgres** opcional vía `TGVAULT_DB_URL`.
- **Auth:** JWT (`python-jose`) + hashing de contraseñas con `bcrypt` directo.
- **Cifrado:** `cryptography` (AES-256-GCM + Scrypt KDF). Compresión `zstandard`. Hash `blake3`.
- **Config:** `pydantic-settings` (env / `.env`).
- **Web UI:** SPA vanilla JS + CSS servida por el servidor (sin paso de build).
- **Desktop:** `pywebview` (incluido); Tauri opcional (scaffold en `desktop/`).
- **Mounts:** `fusepy` (extra `fuse`), `aiohttp` (extra `webdav`).
- **Tests/lint:** `pytest` + `pytest-asyncio`, `ruff`, `mypy`.

---

## 3. Estructura de carpetas

```
.
├── CLAUDE.md                 # este archivo (permanente)
├── CLAUDE_CONTEXT.md         # memoria viva (actualizar durante el desarrollo)
├── README.md                 # documentación de usuario
├── pyproject.toml            # paquete "tgvault-aio" + extras + scripts
├── .env.example              # plantilla de configuración
├── Dockerfile / docker-compose.yml
├── desktop/                  # pywebview + scaffold Tauri (tauri.conf.json)
├── web/                      # nota sobre el frontend React opcional
├── repos/                    # 8 repos fuente del merge (NO se empaquetan)
├── tests/                    # suite pytest (núcleo televault + smoke AIO)
└── src/tgvault/
    ├── __init__.py           # versión + __merged_from__
    ├── settings.py           # Settings unificado (pydantic-settings)
    │
    ├── crypto.py             # ── NÚCLEO televault (reutilizado tal cual) ──
    ├── chunker.py            #    chunking + hashing (blake3)
    ├── compress.py           #    zstd
    ├── models.py             #    FileMetadata / ChunkInfo / VaultIndex (JSON-en-Telegram)
    ├── telegram.py           #    TelegramVault / TelegramConfig (capa MTProto)
    ├── core.py               #    TeleVault (orquestador upload/download/list/stream)
    ├── config.py             #    Config (chunk size, paralelismo, low-resource)
    ├── fuse.py / webdav.py   #    mounts
    ├── snapshot.py / gc.py / watcher.py / schedule.py / backup.py / preview.py
    ├── retry.py / utils.py / logging.py / tui.py
    ├── cli.py                #    CLI original televault (entrypoint `tvt`)
    │
    ├── storage/              # ── ÍNDICE multiusuario (SQLModel) ──
    │   ├── db.py             #    engine + sesión + init_db
    │   ├── models.py         #    User, Storage, Folder, FileEntry, Share
    │   └── repository.py     #    CRUD helpers
    │
    ├── engine/               # ── ORQUESTACIÓN multiusuario ──
    │   ├── manager.py        #    VaultManager: pool de TeleVault por (user, storage)
    │   └── telegram_login.py #    flujo server-side: send code → verify → StringSession
    │
    ├── streaming/            # ── STREAMING ──
    │   └── range.py          #    parse_range + stream_file (Range + descifrado al vuelo)
    │
    ├── server/               # ── FASTAPI ──
    │   ├── app.py            #    create_app() (factory + lifespan + rutas Web UI)
    │   ├── settings→deps.py  #    dependencias: sesión, usuario actual, manager
    │   ├── security.py       #    bcrypt + JWT
    │   ├── schemas.py        #    modelos pydantic de request/response
    │   ├── routers/          #    auth, storages, files, folders, stream, shares, system
    │   ├── templates/        #    index.html, share.html (Jinja2)
    │   └── static/           #    app.css, app.js (SPA)
    │
    ├── extras/imdb.py        # lookup IMDb opcional (httpx)
    └── aio_cli.py            # CLI unificada `tgvault` (serve/desktop/mount/webdav/info)
```

### Convención de capas (importante)
- El **núcleo televault** vive plano en `src/tgvault/*.py` con **imports relativos**
  (`from .crypto import ...`). NO romper esos imports.
- Las **capas AIO** (`storage/`, `engine/`, `streaming/`, `server/`, `extras/`) son
  subpaquetes que importan el núcleo con imports relativos al paquete
  (`from ..core import TeleVault`, `from ..crypto import ...`).
- **Telegram es la fuente de verdad** (metadata en mensajes del canal). La DB es solo
  un **índice** para listar/buscar/compartir rápido; `revalidate` la reconcilia.

---

## 4. Comandos importantes

### Instalación (desarrollo)
```bash
pip install -e ".[dev,webdav,preview]"        # núcleo + servidor + tests
# extras opcionales:
pip install -e ".[fuse]"        # mounts FUSE (requiere WinFsp/libfuse)
pip install -e ".[desktop]"     # app de escritorio (pywebview)
pip install -e ".[postgres]"    # driver psycopg para Postgres
```

### Configuración
```bash
cp .env.example .env            # rellenar TELEGRAM_API_ID/HASH y TGVAULT_SECRET
```

### Ejecutar
```bash
tgvault serve                   # servidor + Web UI en http://localhost:8000 (docs en /docs)
tgvault serve --reload          # desarrollo con auto-reload
tgvault desktop                 # ventana nativa (pywebview)
tgvault info                    # versión + proyectos fusionados
tgvault webdav -c <CHANNEL_ID>  # exponer un canal por WebDAV (rclone)
tgvault mount  -c <CHANNEL_ID> <punto_montaje>   # FUSE (Linux/macOS)
tvt --help                      # power-tools originales (login/upload/download/backup/...)
```

### Tests / calidad
```bash
pytest -q                       # suite completa (objetivo: todo en verde)
pytest tests/test_aio_smoke.py  # solo smoke de las capas AIO (sin red)
ruff check src/                 # lint
ruff check --fix src/           # autofix seguro
mypy src/tgvault                # type-check (no estricto en capas AIO)
```

### Despliegue (Docker)
```bash
docker compose up -d            # sirve en :8000, datos en volumen tgvault-data
# Postgres: descomentar el servicio db en docker-compose.yml y poner
#   TGVAULT_DB_URL=postgresql+psycopg://tgvault:tgvault@db:5432/tgvault en .env
```

### Smoke test manual rápido del servidor
```bash
TGVAULT_SECRET=x python -m uvicorn --factory tgvault.server.app:create_app --port 8123
curl localhost:8123/api/system/health      # {"status":"ok"}
curl localhost:8123/openapi.json           # 20 endpoints
```

---

## 5. Variables de entorno (prefijo `TGVAULT_`, salvo las de Telegram)

| Variable | Default | Descripción |
|---|---|---|
| `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` | — | Credenciales de my.telegram.org (requeridas para operar) |
| `TELEGRAM_SESSION` | — | StringSession Telethon opcional |
| `TGVAULT_HOST` / `TGVAULT_PORT` | `0.0.0.0` / `8000` | Bind del servidor |
| `TGVAULT_SECRET` | `change-me...` | Firma de JWT (CAMBIAR en producción) |
| `TGVAULT_TOKEN_TTL` | `10080` | Vida del token en minutos (7 días) |
| `TGVAULT_DB_URL` | `sqlite:///tgvault.db` | URL del índice (SQLite o Postgres) |
| `TGVAULT_CHUNK_MB` | `256` | Tamaño de chunk en MB |
| `TGVAULT_ENCRYPTION` / `TGVAULT_COMPRESSION` | `true` | Cifrado / compresión por defecto |
| `TGVAULT_LOW_RESOURCE` | `false` | Modo bajo consumo (<2 GB RAM) |

---

## 6. Reglas de trabajo para Claude

1. **Lee `CLAUDE_CONTEXT.md` antes de cambios importantes** y actualízalo al terminar.
2. **No edites `repos/`**: son las fuentes upstream del merge, solo referencia.
3. **No rompas los imports del núcleo televault** (planos, relativos). Si necesitas
   una utilidad del núcleo, impórtala; no la dupliques.
4. **Telegram es la fuente de verdad.** Cualquier dato del índice DB debe poder
   reconstruirse con `revalidate`. No introduzcas estado que solo viva en la DB.
5. **Zero-trust en cifrado:** la contraseña de cifrado **nunca** se persiste; viaja
   por request (header `X-Encryption-Password` o query `pw` en shares).
6. **Mantén los tests en verde.** Si tocas el núcleo, corre `pytest`. Añade tests de
   smoke (sin red) para lógica nueva de las capas AIO.
7. **Estilo:** sigue el código existente; `ruff` con line-length 100. Evita añadir
   `from __future__ import annotations` a `storage/models.py` (rompe relaciones SQLModel).
8. **No persistas secretos** en commits (`.env` está en `.gitignore`).
9. **Commits/push solo si el usuario lo pide.** La rama principal es `main`.
10. Documenta endpoints nuevos: aparecen automáticamente en `/docs` (OpenAPI).

---

## 7. Puntos de extensión frecuentes

- **Nuevo endpoint REST** → crea/edita un router en `server/routers/`, regístralo en
  `server/app.py::create_app`, añade schema en `server/schemas.py`.
- **Nueva operación de almacenamiento** → método en `engine/manager.py` (envuelve
  `TeleVault`), helper de DB en `storage/repository.py`.
- **Nueva columna de índice** → `storage/models.py` (recuerda: reconstruible por revalidate).
- **Nuevo comando CLI** → subcomando en `aio_cli.py` (`tgvault`) o en `cli.py` (`tvt`).
- **Frontend** → `server/static/app.js` + `templates/`. Port React opcional: ver `web/README.md`.
