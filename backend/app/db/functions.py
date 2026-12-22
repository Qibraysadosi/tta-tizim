"""SQL functions that only one of the two databases has."""

from __future__ import annotations

import sqlite3
from typing import Any

from sqlalchemy import Engine, Float, event
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.functions import GenericFunction


class percentile(GenericFunction[float]):
    """`percentile(0.9, column)`: nine out of ten values are not greater; NULL when there are no values.

    A place between two values gives a number between them (`percentile_cont` of PostgreSQL).
    """

    type = Float()
    inherit_cache = True


@compiles(percentile)
def _in_postgresql(element: percentile, compiler: SQLCompiler, **options: Any) -> str:
    fraction, column = (compiler.process(clause, **options) for clause in element.clauses)
    return f"percentile_cont({fraction}) WITHIN GROUP (ORDER BY {column})"


@compiles(percentile, "sqlite")
def _in_sqlite(element: percentile, compiler: SQLCompiler, **options: Any) -> str:
    return f"tta_percentile{compiler.process(element.clause_expr, **options)}"


class _Percentile:
    """The same for SQLite, which calls it row by row."""

    def __init__(self) -> None:
        self._fraction = 0.0
        self._values: list[float] = []

    def step(self, fraction: float, value: float | None) -> None:
        self._fraction = fraction
        if value is not None:
            self._values.append(value)

    def finalize(self) -> float | None:
        if not self._values:
            return None
        values = sorted(self._values)
        place = self._fraction * (len(values) - 1)
        before = int(place)
        after = min(before + 1, len(values) - 1)
        return values[before] + (place - before) * (values[after] - values[before])


@event.listens_for(Engine, "connect")
def _add_to_sqlite(connection: Any, _record: Any) -> None:
    if isinstance(connection, sqlite3.Connection):
        aggregate: Any = _Percentile  # typeshed knows only aggregates of one number
        connection.create_aggregate("tta_percentile", 2, aggregate)
