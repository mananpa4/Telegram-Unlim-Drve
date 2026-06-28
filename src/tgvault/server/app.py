"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .. import __version__
from ..engine import get_manager
from ..storage import init_db
from .routers import auth, files, folders, shares, storages, stream, system

_HERE = Path(__file__).parent
_TEMPLATES = _HERE / "templates"
_STATIC = _HERE / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield
    await get_manager().shutdown()


def create_app() -> FastAPI:
    app = FastAPI(
        title="TgVault AIO",
        version=__version__,
        description="Unlimited Telegram cloud storage — multi-user, sharing, streaming, mounts.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # REST API
    app.include_router(system.router)
    app.include_router(auth.router)
    app.include_router(storages.router)
    app.include_router(folders.router)
    app.include_router(files.router)
    app.include_router(stream.router)
    app.include_router(shares.router)
    app.include_router(shares.public_router)

    # Static + templates (Web UI)
    if _STATIC.exists():
        app.mount("/static", StaticFiles(directory=str(_STATIC)), name="static")
    templates = Jinja2Templates(directory=str(_TEMPLATES))

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def index(request: Request):
        return templates.TemplateResponse(request, "index.html", {"version": __version__})

    @app.get("/s/{token}", response_class=HTMLResponse, include_in_schema=False)
    def share_page(request: Request, token: str):
        return templates.TemplateResponse(request, "share.html", {"token": token})

    return app
