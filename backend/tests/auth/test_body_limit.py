"""How much of a request body is read before anybody knows who sent it, and what the refusal says."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.types import ASGIApp, Message

from app.core.config import get_settings
from app.main import MAX_BODY_SIZE
from app.models.enums import Role
from tests.auth.conftest import AddUser
from tests.auth.helpers import PASSWORD, bearer, error_of

KB = 1024
MB = 1024 * KB
JSON = {"Content-Type": "application/json"}
TOO_LARGE = (413, "body_too_large", {"max_kb": 64})
FILE_TOO_LARGE = (413, "file_too_large", {"max_mb": 1})


def in_one_piece(body: bytes) -> Iterator[bytes]:
    """As a generator, a body goes out without a Content-Length."""
    yield body


def post_piece_by_piece(
    app: ASGIApp, path: str, headers: dict[str, str], pieces: Iterator[bytes]
) -> tuple[int, Any]:
    """What a real server does with a body of unknown size; the test client would collect all of it first."""
    sent: list[Message] = []

    async def receive() -> Message:
        piece = next(pieces, None)
        return {"type": "http.request", "body": piece or b"", "more_body": piece is not None}

    async def send(message: Message) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": path,
        "query_string": b"",
        "headers": [(name.lower().encode(), value.encode()) for name, value in headers.items()],
        "client": ("testclient", 50000),
    }

    async def exchange() -> None:
        await app(scope, receive, send)

    asyncio.run(exchange())
    return sent[0]["status"], json.loads(b"".join(message.get("body", b"") for message in sent))


# --- JSON ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path", ["auth/login", "auth/telegram", "auth/password", "users", "imports/1/mapping"]
)
def test_json_stays_small(client: TestClient, path: str) -> None:
    """Nobody is signed in here: the body is read first and the caller checked afterwards."""
    body = b" " * (MAX_BODY_SIZE + 1)
    for content in (body, in_one_piece(body)):
        response = client.post(f"/api/{path}", content=content, headers=JSON)
        assert error_of(response) == TOO_LARGE
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["cache-control"] == "no-store"


def test_largest_json(client: TestClient, add_user: AddUser) -> None:
    add_user(login="aziza")
    body = json.dumps({"login": "aziza", "password": PASSWORD}).encode().ljust(MAX_BODY_SIZE)
    for content in (body, in_one_piece(body)):
        assert client.post("/api/auth/login", content=content, headers=JSON).status_code == 200


def test_reading_stops_at_the_limit(client: TestClient) -> None:
    """This is what protects the memory: the rest of the body is never asked for."""
    pieces = iter([bytes(KB)] * 1000)
    status, answer = post_piece_by_piece(client.app, "/api/auth/login", JSON, pieces)
    assert (status, answer["detail"]["code"]) == (413, "body_too_large")
    assert len(list(pieces)) == 1000 - 65


def test_body_that_nobody_reads_changes_nothing(client: TestClient) -> None:
    body = bytes(MAX_BODY_SIZE + 1)
    assert client.request("GET", "/api/health", content=body).json()["status"] == "ok"
    assert client.post("/api/auth/logout", content=body).status_code == 204
    assert client.post("/api/yoq", content=body).status_code == 404


def test_endpoint_with_a_limit_of_its_own(client: TestClient) -> None:
    assert isinstance(client.app, FastAPI)

    @client.app.post("/api/sinov", max_body_size=200 * KB)
    async def probe(request: Request) -> int:
        return len(await request.body())

    for size in (MAX_BODY_SIZE + 1, 200 * KB):
        assert client.post("/api/sinov", content=bytes(size)).json() == size
    for content in (bytes(200 * KB + 1), in_one_piece(bytes(200 * KB + 1))):
        refused = client.post("/api/sinov", content=content)
        assert error_of(refused) == (413, "body_too_large", {"max_kb": 200})


# --- Uploaded files -----------------------------------------------------------------------------------


@pytest.fixture
def admin(client: TestClient, add_user: AddUser, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Signed in as an administrator, while files may have 1 MB."""
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    client.headers.update(bearer(add_user(Role.ADMIN)))
    return client


def form_with_file(size: int) -> tuple[dict[str, str], bytes]:
    """Headers and body of an upload; the file is a table with one long line."""
    head = b'--b\r\nContent-Disposition: form-data; name="file"; filename="a.csv"\r\n\r\n'
    return {"Content-Type": "multipart/form-data; boundary=b"}, head + b"ism;".ljust(size) + b"\r\n--b--\r\n"


def test_file_of_the_largest_size(admin: TestClient) -> None:
    headers, body = form_with_file(MB)
    for content in (body, in_one_piece(body)):
        response = admin.post("/api/imports", content=content, headers=headers)
        assert (response.status_code, response.json()["file_size"]) == (201, MB)


@pytest.mark.parametrize("size", [MB + 1, 2 * MB])
def test_larger_file(admin: TestClient, size: int) -> None:
    headers, body = form_with_file(size)
    for content in (body, in_one_piece(body)):
        assert error_of(admin.post("/api/imports", content=content, headers=headers)) == FILE_TOO_LARGE


def test_refusal_of_a_huge_file_has_the_same_code(admin: TestClient) -> None:
    """Above the framework's own limit for the endpoint, too: a browser declares the size of what it sends."""
    headers = {"Content-Type": "multipart/form-data; boundary=b", "Content-Length": str(5000 * MB)}
    assert error_of(admin.post("/api/imports", content=b"--b", headers=headers)) == FILE_TOO_LARGE


def test_large_file_in_large_pieces(admin: TestClient) -> None:
    headers, body = form_with_file(5 * MB)
    pieces = iter([body[start : start + 320 * KB] for start in range(0, len(body), 320 * KB)])
    headers |= {"Authorization": admin.headers["authorization"]}
    status, answer = post_piece_by_piece(admin.app, "/api/imports", headers, pieces)
    assert (status, answer["detail"]) == (413, {"code": "file_too_large", "params": {"max_mb": 1}})
    assert len(list(pieces)) == 17 - 4  # 4 pieces of 320 KB are more than 1 MB


def test_upload_is_not_read_without_a_permission(client: TestClient) -> None:
    pieces = iter([bytes(KB)] * 10)
    headers, _body = form_with_file(1)
    status, answer = post_piece_by_piece(client.app, "/api/imports", headers, pieces)
    assert (status, answer["detail"]["code"]) == (401, "not_authenticated")
    assert len(list(pieces)) == 10
