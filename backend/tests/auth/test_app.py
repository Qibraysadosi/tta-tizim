"""The application shell: error answers, security headers, the built frontend, unknown addresses."""

from __future__ import annotations

import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic_core import PydanticSerializationError
from starlette.types import Receive, Scope, Send

from app.api.errors import ApiError
from app.core.config import get_settings
from app.main import create_app
from app.models import User
from app.models.enums import Role
from tests.auth.helpers import error_of

BACKEND = Path(__file__).resolve().parents[2]
PAGE = "<!doctype html><title>Panel</title>"
SCRIPT = "console.log('panel')"
SECRET = "SECRET_KEY=maxfiy"


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """The application together with a built frontend; secrets lie next to the public directory."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(PAGE)
    (dist / "favicon.svg").write_text("<svg/>")
    (dist / "assets" / "index-a1b2.js").write_text(SCRIPT)
    (tmp_path / ".env").write_text(SECRET)
    (dist / "assets" / "link.txt").symlink_to(tmp_path / ".env")
    monkeypatch.setattr(get_settings(), "frontend_dist", dist)
    return TestClient(create_app())  # not started as a context: these tests need no database


@pytest.fixture
def bare(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """The API alone, as in development before the frontend has been built."""
    monkeypatch.setattr(get_settings(), "frontend_dist", tmp_path / "yoq")
    return TestClient(create_app())  # not started as a context: these tests need no database


def test_error_params_may_be_dates_but_not_rows(client: TestClient) -> None:
    assert isinstance(client.app, FastAPI)

    @client.app.get("/api/sinov")
    def probe() -> None:
        raise ApiError(409, "sinov", headers={"X-Sinov": "1"}, day=date(2026, 12, 22), role=Role.ADMIN)

    @client.app.get("/api/sinov-qator")
    def careless() -> None:
        raise ApiError(409, "sinov", user=User(password_hash="maxfiy"))

    response = client.get("/api/sinov")
    assert error_of(response) == (409, "sinov", {"day": "2026-12-22", "role": "admin"})
    assert response.headers["x-sinov"] == "1"
    with pytest.raises(PydanticSerializationError):
        client.get("/api/sinov-qator")


def test_unexpected_error(client: TestClient) -> None:
    """The user gets a code like for any other error, the details stay in the log."""
    assert isinstance(client.app, FastAPI)

    @client.app.get("/api/sinov")
    def crash() -> None:
        raise RuntimeError("maxfiy tafsilot")

    response = TestClient(client.app, raise_server_exceptions=False).get("/api/sinov")
    assert error_of(response) == (500, "server_error", {})
    ordinary = client.get("/api/auth/me").headers
    for name in (
        "content-security-policy",
        "permissions-policy",
        "referrer-policy",
        "x-content-type-options",
    ):
        assert response.headers[name] == ordinary[name]
    assert response.headers["cache-control"] == "no-store"
    with pytest.raises(RuntimeError, match="maxfiy tafsilot"):  # the server writes it into the log
        client.get("/api/sinov")


# --- Security headers ---------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/", "/assets/index-a1b2.js", "/api/auth/me", "/api/yoq"])
def test_security_headers_are_everywhere(site: TestClient, path: str) -> None:
    headers = site.get(path).headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "same-origin"
    assert "camera=()" in headers["permissions-policy"]
    policy = dict(part.split(" ", 1) for part in headers["content-security-policy"].split("; "))
    assert policy == {
        "default-src": "'self'",
        "script-src": "'self' https://telegram.org",
        "img-src": "'self' data:",
        "object-src": "'none'",
        "base-uri": "'self'",
        "form-action": "'self'",
        "frame-ancestors": "'self' https://web.telegram.org https://*.telegram.org",
    }
    assert "x-frame-options" not in headers  # it would keep Telegram from showing the Mini App


def test_api_answers_are_never_stored(site: TestClient) -> None:
    for path in ("/api/auth/me", "/api/yoq", "/api", "/api/openapi.json"):
        assert site.get(path).headers["cache-control"] == "no-store", path


def test_docs_page_may_load_swagger(site: TestClient) -> None:
    response = site.get("/api/docs")
    assert response.status_code == 200
    policy = response.headers["content-security-policy"]
    assert "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net;" in policy
    assert "frame-ancestors 'self' https://web.telegram.org" in policy
    assert "'unsafe-inline'" not in site.get("/api/openapi.json").headers["content-security-policy"]


def test_docs_can_be_switched_off(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "enable_docs", False)
    monkeypatch.setattr(get_settings(), "frontend_dist", tmp_path)
    client = TestClient(create_app())
    assert client.get("/api/docs").status_code == 404
    assert client.get("/api/openapi.json").status_code == 404


# --- The frontend -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path", ["/", "/index.html", "/lidlar", "/guruhlar/12", "/apiary", "/assets", "/a.b"]
)
def test_every_page_address_opens_the_app(site: TestClient, path: str) -> None:
    response = site.get(path)
    assert (response.status_code, response.text) == (200, PAGE)
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert response.headers["cache-control"] == "no-cache"  # a new version shows up at once


def test_unchanged_page_is_not_sent_again(site: TestClient) -> None:
    etag = site.get("/lidlar").headers["etag"]
    response = site.get("/lidlar", headers={"If-None-Match": etag})
    assert (response.status_code, response.content) == (304, b"")
    assert response.headers["cache-control"] == "no-cache"


def test_files(site: TestClient) -> None:
    script = site.get("/assets/index-a1b2.js")
    assert (script.status_code, script.text) == (200, SCRIPT)
    assert "/javascript" in script.headers["content-type"]
    assert script.headers["cache-control"] == "public, max-age=31536000, immutable"
    icon = site.get("/favicon.svg")
    assert (icon.text, icon.headers["cache-control"]) == ("<svg/>", "no-cache")


def test_missing_asset_is_not_replaced_by_the_page(site: TestClient) -> None:
    response = site.get("/assets/index-eski.js")
    assert response.status_code == 404
    assert "immutable" not in response.headers.get("cache-control", "")


@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
@pytest.mark.parametrize("path", ["/api", "/api/", "/api/yoq", "/api/yoq/index.html"])
def test_unknown_api_addresses(site: TestClient, bare: TestClient, method: str, path: str) -> None:
    for client in (site, bare):
        response = client.request(method, path, headers={"Accept": "text/html"})
        assert (response.status_code, response.json()) == (404, {"detail": "Not Found"})


def test_wrong_method_is_told_from_a_wrong_address(site: TestClient, bare: TestClient) -> None:
    for client in (site, bare):
        assert client.get("/api/auth/login").status_code == 405
    assert site.post("/lidlar").status_code == 405
    assert bare.get("/lidlar").status_code == 404


@pytest.mark.parametrize(
    "path",
    [
        "/../.env",
        "/../../.env",
        "/lidlar/../../.env",
        "/assets/../../.env",
        "/..\\.env",
        "/{parent}/.env",  # an absolute path after the first slash
        "//{parent}/.env",
        "/assets//{parent}/.env",
        "/assets/link.txt",  # a symbolic link that leads out
        "/.env",
        "/.env\x00.html",
        "/\x00",
        "/" + "a" * 5000,
    ],
)
def test_nothing_outside_the_directory_is_served(site: TestClient, tmp_path: Path, path: str) -> None:
    path = path.replace("{parent}", str(tmp_path))

    async def server(scope: Scope, receive: Receive, send: Send) -> None:
        """HTTP clients tidy up `..` before sending; an attacker does not."""
        await site.app({**scope, "path": path}, receive, send)

    response = TestClient(server).get("/")
    assert SECRET not in response.text
    assert (response.status_code, response.text) in [(200, PAGE), (404, '{"detail":"Not Found"}')]


def test_services_can_be_imported_first() -> None:
    """They raise errors defined in `app.api`, whose routes import them in turn: an easy circle to close."""
    for module in ("app.services.users", "app.api.errors", "app.api.deps"):
        subprocess.run([sys.executable, "-c", f"import {module}"], cwd=BACKEND, check=True)  # noqa: S603
