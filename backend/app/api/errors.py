"""Errors that a panel user can be told about.

The body carries a code, never a sentence: `{"detail": {"code": "login_taken", "params": {}}}`. The frontend
finds the text for the code in its dictionary and fills in `params`. Services may raise these errors too.
Input that does not fit the schema of an endpoint is answered in FastAPI's shape: 422 with a list of problems.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from pydantic_core import to_jsonable_python
from starlette.exceptions import HTTPException
from starlette.middleware.body_limit import MAX_BODY_SIZE_SCOPE_KEY


class Reason(BaseModel):
    """Why a request was refused."""

    code: str = Field(description='"login_taken": the frontend has a text for every code')
    params: dict[str, Any] = Field(description='What the text needs: `{"max_days": 731}`')


class InputProblem(BaseModel):
    """Input that does not fit the schema, as pydantic describes it, without the input itself."""

    type: str
    loc: list[str | int]
    msg: str
    ctx: dict[str, float]


class Refusal(BaseModel):
    """The body of every answer with a status from 400 on."""

    detail: Reason | list[InputProblem] = Field(description="A list: input that does not fit, with 422 only")


# For the description of the API. It takes the place of FastAPI's own 422, which has another shape.
REFUSALS: dict[int | str, dict[str, Any]] = {"4XX": {"model": Refusal, "description": "Refused"}}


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


async def handle_validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    """FastAPI's answer without what was typed: that may be a password. Of `ctx` only the limits are left."""
    detail = [
        {
            "type": problem["type"],
            "loc": problem["loc"],
            "msg": problem["msg"],
            "ctx": {
                name: value for name, value in problem.get("ctx", {}).items() if type(value) in (int, float)
            },
        }
        for problem in error.errors()
    ]
    return JSONResponse({"detail": detail}, status_code=422)


async def handle_large_body(request: Request, _error: HTTPException) -> JSONResponse:
    """The body exceeds the limit that applies to this endpoint, see MAX_BODY_SIZE in app/main.py."""
    limit = request.scope[MAX_BODY_SIZE_SCOPE_KEY]
    return await handle_api_error(request, ApiError(413, "body_too_large", max_kb=limit // 1024))
