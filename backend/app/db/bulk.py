"""Writing thousands of rows with one statement. PostgreSQL only: there it saves two thirds of the time."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, Table, bindparam, column, func, literal, literal_column, or_, select, tuple_
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Session


def upsert_changed(
    db: Session, table: Table, key: str, rows: list[dict[str, Any]], **stamp: datetime
) -> tuple[int, int]:
    """Insert rows, or update those that have the same `key`. Returns how many are new and how many changed.

    A row that would stay the same is left alone. `stamp` is written with the others, but is no change itself.
    """
    if not rows:
        return 0, 0
    names = list(rows[0])
    given = (
        func.jsonb_to_recordset(bindparam("rows", rows, JSONB))
        .table_valued(*(column(name, table.c[name].type) for name in names), name="given")
        .render_derived(with_types=True)
    )
    compared = [name for name in names if name != key]
    before, after = (tuple_(*(side[name] for name in compared)) for side in (table.c, given.c))
    differs = or_(table.c[key].is_(None), before.is_distinct_from(after))
    stamps = [literal(value, table.c[name].type) for name, value in stamp.items()]
    source = select(*given.c, *stamps).outerjoin(table, table.c[key] == given.c[key]).where(differs)
    statement = insert(table).from_select([*names, *stamp], source)
    statement = statement.on_conflict_do_update(
        index_elements=[key], set_={name: statement.excluded[name] for name in (*compared, *stamp)}
    )
    # Only a row that has just been inserted has no transaction that replaced an older version of it.
    are_new = db.scalars(statement.returning(literal_column("xmax = 0", Boolean))).all()
    return sum(are_new), len(are_new) - sum(are_new)
