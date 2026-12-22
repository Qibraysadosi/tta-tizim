"""Splitting long id lists so that a single SQL statement stays within the limits of every database."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from itertools import islice
from typing import TypeVar

T = TypeVar("T")

SQL_CHUNK = 2000


def chunked(values: Iterable[T], size: int = SQL_CHUNK) -> Iterator[list[T]]:
    iterator = iter(values)
    while chunk := list(islice(iterator, size)):
        yield chunk
