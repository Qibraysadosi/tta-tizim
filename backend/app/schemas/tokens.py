"""Bodies of the token management for the ingest API (TZ 4.9)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.models.enums import TokenScope
from app.schemas.common import PLAIN_TEXT

TokenName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=PLAIN_TEXT)
]


class TokenCreate(BaseModel):
    name: TokenName = Field(description="Who gets the token, for example the name of a bot")
    scopes: set[TokenScope] = Field(min_length=1)


class TokenOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    prefix: str = Field(description="First characters of the token: enough to recognise it, not to use it")
    scopes: list[TokenScope]
    created_at: datetime
    created_by_id: int | None
    last_used_at: datetime | None = Field(description="To the minute; null: never used")
    revoked_at: datetime | None = Field(description="null: the token works")


class TokenCreated(TokenOut):
    token: str = Field(description="The token itself. This answer is the only place that ever shows it")
