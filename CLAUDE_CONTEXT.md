# CLAUDE_CONTEXT.md — Memoria viva de TgVault AIO

> Estado real del desarrollo. **Actualizar tras cada tarea o decisión relevante.**
> Para arquitectura/comandos estables, ver [`CLAUDE.md`](./CLAUDE.md).

- **Última actualización:** 2026-06-26
- **Versión:** 1.0.0
- **Rama:** `main` (commit inicial `bbdb895`; el merge AIO aún **sin commitear**)
- **Estado global:** ✅ MVP funcional end-to-end. Servidor, Web UI, CLI, índice
  multiusuario y streaming construidos y verificados. Falta pulido y pruebas con
  cuentas reales de Telegram.

---

## 1. Estado actual del desarrollo

El merge de los 8 repos (`repos/`) en un único paquete Python `tgvault` está
**completo en estructura y funciona**:

- Instalación `pip install -e .[dev,webdav,preview]` correcta.
- **178/178 tests pasan** (`pytest`).
- Los 23 módulos AIO importan sin error.
- Servidor arranca, sirve Web UI + estáticos, OpenAPI con **20 endpoints**.
- Flujo verificado por HTTP: register → login (JWT) → `/me` → `/api/storages`
  responde 409 correctamente cuando falta vincular Telegram (cadena de auth OK).
- Primer usuario registrado se marca como `is_admin`.

> ⚠️ **No verificado todavía con un Telegram real**: subida/descarga/streaming
> contra un canal requieren `TELEGRAM_API_ID/HASH` + login. La lógica está portada
> de televault (probada upstream) pero falta una pasada e2e con credenciales.

---

## 2. Funcionalidades implementadas ✅

### Núcleo (reutilizado de televault, con tests)
- Cifrado AES-256-GCM (Scrypt KDF), chunking paralelo, compresión zstd, hashing blake3.
- Cliente Telethon (`TelegramVault`): login, canales, upload/download de chunks,
  índice como mensaje JSON, list/search/delete.
- Orquestador `TeleVault`: upload/download/list/stream/snapshot/gc.
- Mounts FUSE y WebDAV. Scheduler, watcher, backup CLI (`tvt`).

### Capas AIO nuevas
- **Settings unificado** (`settings.py`) vía pydantic-settings (env/`.env`).
- **Índice multiusuario** (`storage/`): tablas `User`, `Storage`, `Folder`,
  `FileEntry`, `Share` en SQLModel (SQLite por defecto, Postgres opcional).
- **VaultManager** (`engine/manager.py`): pool de `TeleVault` por (usuario, storage),
  + operaciones upload/download/list/delete/metadata.
- **Login Telegram server-side** (`engine/telegram_login.py`): send-code → verify
  (con soporte 2FA) → guarda `StringSession` en el usuario.
- **Streaming Range** (`streaming/range.py`): `parse_range` + `stream_file` con
  descifrado al vuelo; seek eficiente para archivos no comprimidos, fallback
  secuencial para comprimidos.
- **Servidor FastAPI** (`server/`):
  - Auth JWT + bcrypt; vinculación de cuenta Telegram.
  - Routers: `auth`, `storages` (+ `revalidate`), `files` (upload/list/search/
    download/delete), `folders`, `stream` (Range/206), `shares` (gestión + público),
    `system` (health/info).
  - **Web UI** SPA (`static/app.js` + `app.css` + `templates/index.html`):
    login/registro, vinculación Telegram, selector de storage, listado, upload con
    barra de progreso, descarga, reproductor modal, creación de share.
  - **Página pública de share** (`templates/share.html`) con prompt de contraseña.
- **Sharing**: links con expiración, límite de descargas, contraseña opcional,
  revocables; endpoints públicos de info/download/stream.
- **CLI unificada** `tgvault` (`aio_cli.py`): `serve`, `desktop`, `mount`, `webdav`, `info`.
- **Desktop** vía pywebview (`tgvault desktop`).
- **Docker**: `Dockerfile` + `docker-compose.yml` (volumen de datos, Postgres comentado).
- **Extras**: lookup IMDb opcional (`extras/imdb.py`).

---

## 3. Funcionalidades en progreso / parcialmente hechas 🚧

- **Reproductor web**: actualmente **bufferiza el media vía `fetch`→blob** porque el
  tag `<video>` no puede enviar el header `Authorization`. El backend YA soporta
  `Range`/206 (y se usa de verdad en los shares públicos vía `<video src>`), pero el
  seeking nativo autenticado dentro de la Web UI logueada aún no está. → Ver tarea T1.
- **Frontend React** (de Telegram-Drive): documentado como upgrade opcional en
  `web/README.md`, **no portado**. La SPA vanilla cubre todo el flujo funcionalmente.
- **Desktop Tauri**: solo scaffold (`desktop/tauri.conf.json` + README). El camino
  funcional listo es pywebview.

---

## 4. Tareas pendientes (backlog)

| ID | Prioridad | Tarea |
|----|-----------|-------|
| T1 | Alta | Seeking nativo autenticado en el reproductor (tokens de stream firmados en query, p. ej. `?st=<jwt-corto>`), reemplazando el buffering por blob. |
| T2 | Alta | Pasada e2e real con credenciales Telegram: subir, listar, descargar, stream con seeking, share, revalidate. |
| T3 | Media | Carpetas en la Web UI (el backend ya tiene `folders`; la UI aún no navega carpetas ni asigna `folder_id` en upload). |
| T4 | Media | Cifrar/proteger `telegram_session` en reposo en la DB (hoy se guarda en claro en la fila `User`). |
| T5 | Media | Progreso de descarga/stream en la UI; manejo de errores más rico. |
| T6 | Baja | Panel de gestión de shares en la UI (listar/revocar). |
| T7 | Baja | Port del frontend React (web/README.md) si se quiere UI más rica. |
| T8 | Baja | Integrar IMDb (`extras/imdb.py`) en una "media library" del frontend. |
| T9 | Baja | Tests de integración del servidor con `TestClient` (mockeando Telethon). |
| T10 | Baja | Migraciones de DB (Alembic) si el esquema evoluciona en producción. |

---

## 5. Decisiones técnicas tomadas

1. **Backend en Python** (elección del usuario). televault es el núcleo por ser el
   código Python más maduro y con más features. *(decidido en sesión de diseño)*
2. **Telethon/MTProto** como capa común (televault + StreamVault). Habilita archivos
   ≤ 2 GB y streaming, evitando el límite de 50 MB del bot-API.
3. **FastAPI + Uvicorn** para servidor/API (async, OpenAPI, `StreamingResponse` con Range).
4. **SQLite por defecto, Postgres opcional**. Telegram sigue siendo la fuente de
   verdad; la DB es índice reconstruible con `revalidate`.
5. **Construcción en la raíz del proyecto** (no en subcarpeta `aio/`), conservando
   `repos/` como fuente. *(elección del usuario)*
6. **Núcleo televault copiado plano** en `src/tgvault/*.py` (imports relativos
   intactos → sus tests siguen pasando). Las capas AIO se añaden como subpaquetes encima.
7. **bcrypt directo** en vez de `passlib` (passlib 1.7.4 es incompatible con bcrypt 5.x).
8. **Zero-trust de cifrado**: la contraseña de cifrado nunca se persiste; va por
   request (header `X-Encryption-Password` / query `pw`).
9. **Web UI vanilla servida por el backend** (sin build) para entregar UI funcional
   sin toolchain; React queda como opción.
10. **Desktop = pywebview** como camino funcional; Tauri como scaffold opcional.

---

## 6. Problemas conocidos ⚠️

- **`storage/models.py` NO debe llevar `from __future__ import annotations`**: rompe la
  resolución de relaciones de SQLModel (`relationship("list['Storage']")`). Ya retirado.
- **Reproductor logueado bufferiza por blob** (no seek nativo) — ver T1.
- **`telegram_session` en claro** en la DB — ver T4. Proteger el fichero/instancia de DB.
- **Sin migraciones**: `init_db()` hace `create_all`; cambios de esquema en una DB
  existente requieren migración manual (o Alembic, T10).
- **CORS abierto** (`allow_origins=["*"]`) — endurecer antes de exponer públicamente.
- **`_LoginStore` en memoria**: los logins Telegram pendientes se pierden al reiniciar
  el servidor (aceptable; TTL 600 s).
- **Config dir del núcleo** sigue llamándose `televault` (en `config.py`/`telegram.py`);
  inofensivo, pero a tener en cuenta si se quiere aislar de una instalación televault previa.

---

## 7. Próximos pasos recomendados (orden sugerido)

1. **T2** — Validar e2e con un Telegram real (desbloquea confianza en todo lo demás).
2. **T1** — Seeking nativo del reproductor con token de stream firmado.
3. **T4** — Proteger `telegram_session` en reposo.
4. **T3 + T5** — Carpetas y feedback de progreso en la Web UI.
5. Endurecer para producción: CORS, secret obligatorio, rate-limiting básico.
6. (Opcional) Commit inicial del merge en una rama y abrir PR.

---

## 8. Notas para retomar en una nueva sesión

- Para entender el flujo de una subida: `server/routers/files.py::upload_file` →
  `engine/manager.py::upload` → `core.TeleVault.upload` (núcleo) → se indexa en
  `storage` con `repository.upsert_file`.
- Para streaming: `server/routers/stream.py` → `streaming/range.py::stream_file`
  (usa `vault.telegram.download_chunk` + `crypto.decrypt_chunk` + `compress`).
- Para shares públicos: `server/routers/shares.py` (`public_router`) +
  `templates/share.html`.
- Smoke tests rápidos sin red: `tests/test_aio_smoke.py` (range, JWT, shares, app factory).
- Verificación de servidor: arrancar `tgvault serve` y `curl /api/system/health`.
