"""Application factory."""

from __future__ import annotations

from fastapi import FastAPI

from app import __version__
from app.api import api_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    docs = settings.enable_docs
    app = FastAPI(
        title="TTA nazorat paneli",
        version=__version__,
        docs_url="/api/docs" if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
    )
    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
