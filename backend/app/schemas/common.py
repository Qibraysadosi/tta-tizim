"""Types shared by many endpoints."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")

# Bounds that no real request reaches. They turn absurd values into a 422 answer; without them such values
# would overflow the database's integers or the date arithmetic and end in a 500.
RowId = Annotated[int, Field(ge=1, le=2**31 - 1)]
Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2099, 12, 31))]

# For names, codes and search texts: no control characters (PostgreSQL refuses NUL in any text).
PLAIN_TEXT = r"^[^\x00-\x1f\x7f]*$"


class PageQuery(BaseModel):
    """Query parameters of a paged list; declare as `Annotated[PageQuery, Query()]`."""

    page: int = Field(default=1, ge=1, le=1_000_000)
    page_size: int = Field(default=50, ge=1, le=200)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page(BaseModel, Generic[T]):
    """One page of a list, together with the size of the whole list."""

    items: list[T]
    total: int
    page: int
    page_size: int
