# TgVault AIO — Desktop

Two ways to get a native desktop window. Both wrap the same local FastAPI
server + Web UI, so features stay in sync with the server.

## Option A — pywebview (ready to run, recommended)

No extra toolchain needed; pure Python.

```bash
pip install "tgvault-aio[desktop]"
tgvault desktop          # starts the server on 127.0.0.1 and opens a window
```

## Option B — Tauri shell (optional, smaller binary)

For a signed, auto-updating native binary you can wrap the same UI with Tauri.
The provided `tauri.conf.json` points the webview at the local server. You need
the Rust toolchain + Tauri CLI.

```bash
# 1) run the backend
tgvault serve
# 2) in this folder
npm create tauri-app@latest   # or use the existing config
npm run tauri dev
```

`tauri.conf.json` is a minimal starting point: it loads `http://localhost:8000`.
For production you would bundle a sidecar that launches `tgvault serve`
automatically (see Tauri "sidecar/external binaries" docs). The UI itself is the
React-inspired vanilla app served at `/` — no rebuild required.
