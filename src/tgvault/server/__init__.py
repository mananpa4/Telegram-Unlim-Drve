"""FastAPI server: REST API + Web UI + auth + sharing + streaming."""

from .app import create_app

__all__ = ["create_app"]
