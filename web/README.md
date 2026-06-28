# Web UI

The production Web UI currently ships **inside the server** as a lightweight
vanilla-JS SPA at `src/tgvault/server/static/` + `templates/`, served at `/`.
It consumes the same REST API documented at `/docs`, so it stays in sync with
the backend with zero build step.

## Optional: React frontend (Telegram-Drive port)

`repos/Telegram-Drive-main/app/src` contains a polished React/Tauri UI. To use it
as the frontend instead of the bundled SPA:

1. Copy `app/src` here and `npm install`.
2. Replace its Tauri `invoke(...)` calls with `fetch` calls to the REST API
   (`/api/auth`, `/api/storages`, `/api/.../files`, `/api/.../stream`, `/api/shares`).
3. `npm run build` and point the server's `StaticFiles` mount at the build output
   (or let Tauri/desktop load the dev server).

The bundled SPA already covers auth, Telegram linking, storages, upload,
download, streaming and sharing — the React port is an optional upgrade.
