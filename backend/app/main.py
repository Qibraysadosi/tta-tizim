"""Application factory: the API, the built frontend and the security headers around both."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import __version__
from app.api import create_api_router
from app.api.errors import ApiError, handle_api_error
from app.core.config import get_settings
from app.db.session import get_sessionmaker
from app.services.importers import service as import_jobs

DOCS_PATH = "/api/docs"

# Only our own files, plus the script that every Telegram Mini App has to load. Telegram's web clients
# show Mini Apps in a frame, all other sites are not allowed to.
CONTENT_POLICY = {
    "default-src": "'self'",
    "script-src": "'self' https://telegram.org",
    "img-src": "'self' data:",
    "object-src": "'none'",
    "base-uri": "'self'",
    "form-action": "'self'",
    "frame-ancestors": "'self' https://web.telegram.org https://*.telegram.org",
}
# Swagger UI comes from a CDN and is started by an inline script.
DOCS_POLICY = CONTENT_POLICY | {
    "script-src": "'self' 'unsafe-inline' https://cdn.jsdelivr.net",
    "style-src": "'self' 'unsafe-inline' https://cdn.jsdelivr.net",
    "img-src": "'self' data: https://fastapi.tiangolo.com",
}


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Clean up after the previous run before the first request is accepted."""
    sessions = app.dependency_overrides.get(get_sessionmaker, get_sessionmaker)()
    import_jobs.on_startup(sessions)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    docs = settings.enable_docs
    app = FastAPI(
        title="TTA nazorat paneli",
        version=__version__,
        docs_url=DOCS_PATH if docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs else None,
        swagger_ui_oauth2_redirect_url=None,
        lifespan=lifespan,
    )
    app.add_middleware(SecurityHeaders)
    app.exception_handler(ApiError)(handle_api_error)
    app.include_router(create_api_router(), prefix="/api")
    if settings.frontend_dist.is_dir():
        # The router's fallback and not a mount at "/", which would also swallow "405 Method Not Allowed".
        app.router.default = Frontend(directory=settings.frontend_dist)
    return app


class SecurityHeaders:
    """Adds the security headers to every response. Plain ASGI, so that large downloads are not buffered."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(_security_headers(scope["path"]))
            await send(message)

        await self.app(scope, receive, send_with_headers)


def _security_headers(path: str) -> dict[str, str]:
    policy = DOCS_POLICY if path == DOCS_PATH else CONTENT_POLICY
    headers = {
        "Content-Security-Policy": "; ".join(f"{name} {sources}" for name, sources in policy.items()),
        "Permissions-Policy": "camera=(), geolocation=(), microphone=(), payment=(), usb=()",
        "Referrer-Policy": "same-origin",
        "X-Content-Type-Options": "nosniff",
    }
    if _is_api(path):
        headers["Cache-Control"] = "no-store"
    return headers


class Frontend(StaticFiles):
    """The built single-page app: files as they are, every other address opens `index.html`.

    `StaticFiles` refuses paths and symbolic links that lead out of the directory.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        if _is_api(scope["path"]):
            raise HTTPException(404)
        # Vite puts a hash of the content into the names under assets/, so these files never change. A
        # missing one belongs to an older build: it has to be a 404, not a page in place of a script.
        if path.startswith("assets/"):
            response = await super().get_response(path, scope)
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            return response
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404:
                raise
            response = await super().get_response("index.html", scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


def _is_api(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


app = create_app()
