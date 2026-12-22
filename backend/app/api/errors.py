"""Errors that a panel user can be told about.

The body carries a code, never a sentence: `{"detail": {"code": "login_taken", "params": {}}}`. The frontend
finds the text for the code in its dictionary and fills in `params`. Services may raise these errors too.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic_core import to_jsonable_python


class ApiError(Exception):
    """A request that is refused for a reason the user can understand."""

    def __init__(
        self, status: int, code: str, *, headers: Mapping[str, str] | None = None, **params: Any
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.headers = headers
        self.params = params


async def handle_api_error(_request: Request, error: ApiError) -> JSONResponse:
    # RFC 9110: every 401 answer names the way to sign in.
    headers = {"WWW-Authenticate": "Bearer"} if error.status == 401 else {}
    return JSONResponse(
        {"detail": {"code": error.code, "params": to_jsonable_python(error.params)}},
        status_code=error.status,
        headers=headers | dict(error.headers or {}),
    )
