"""Signing in from a test."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.core.security import TokenKind, create_token
from app.models import User

PASSWORD = "bahor-2026-gul"


def bearer(user: User) -> dict[str, str]:
    """Authorization header of a signed-in user, without going through the sign-in endpoint."""
    return {"Authorization": f"Bearer {create_token(TokenKind.ACCESS, user.id, user.token_version)}"}


def sign_in(client: TestClient, login: str, password: str = PASSWORD, **headers: str) -> Any:
    """POST /api/auth/login; header names are given with underscores."""
    named = {name.replace("_", "-"): value for name, value in headers.items()}
    return client.post("/api/auth/login", json={"login": login, "password": password}, headers=named)


def error_of(response: Any) -> tuple[int, str, dict[str, Any]]:
    """(status, code, params) of an ApiError answer."""
    detail = response.json()["detail"]
    assert set(detail) == {"code", "params"}
    return response.status_code, detail["code"], detail["params"]
