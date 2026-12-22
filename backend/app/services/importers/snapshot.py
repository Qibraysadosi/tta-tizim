"""Writing the rows of a file into the table that mirrors it: sheet rows, voucher citizens, ad spend.

Every row has a key that stays the same from file to file. Uploading a file again therefore changes nothing,
and a newer file changes only what is different in it. An importer calls `upsert` and, when its file is a
full list, `leave_out` with the rows that were missing.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from typing import Any, cast

from sqlalchemy import ColumnElement, CursorResult, func, insert, select, update

from app.core.chunks import chunked
from app.db.base import FileText
from app.models import AdSpend, SheetEnrollment, VoucherCitizen
from app.services.importers.base import CONFIRMED, ImportContext, ImportQuestion

# Question of the column wizard: is the file the whole list? Then whoever is missing from it is gone.
FULL_SNAPSHOT = "full_snapshot"
# The answer is remembered for later files. One of them may be only a part of the list, say one district:
# when more people than this would disappear at once, the user is asked again.
MAX_LOSS, SMALL_LOSS = 0.2, 20

Values = dict[str, Any]


def upsert(
    ctx: ImportContext,
    model: type[SheetEnrollment | VoucherCitizen | AdSpend],
    rows: Mapping[str, Values],
    *,
    place: Collection[str] = (),
) -> list[int]:
    """Add new rows, update changed ones and count them all in the report.

    `rows` maps row keys to column values; all rows name the same columns, with numbers already rounded to
    the precision of the column. A change in `place` columns alone, such as a row that moved down by a line,
    is saved but not counted as an update. Returns the ids of stored rows that the file does not contain.
    """
    columns = {name: getattr(model, name) for name in next(iter(rows.values()), {})}
    stored = ctx.db.execute(select(model.id, model.row_key, *columns.values()))
    missing = {row.row_key: row for row in stored}
    dialect = ctx.db.get_bind().dialect
    texts = {name: column.type for name, column in columns.items() if isinstance(column.type, FileText)}
    new, changed, moved = [], [], []
    for key, given in rows.items():
        # As the texts will be stored: an overlong cell must not look changed in every upload.
        values = given | {name: kind.process_bind_param(given[name], dialect) for name, kind in texts.items()}
        old = missing.pop(key, None)
        if old is None:
            new.append({"row_key": key, "import_batch_id": ctx.batch.id, **values})
            continue
        differences = {name for name, value in values.items() if getattr(old, name) != value}
        if differences.difference(place):
            changed.append({"id": old.id, "import_batch_id": ctx.batch.id, **values})
            continue
        ctx.report.skipped += 1
        if differences:
            moved.append({"id": old.id, **{name: values[name] for name in place}})
    ctx.report.new += len(new)
    ctx.report.updated += len(changed)

    # Without `render_nulls` rows with different empty cells would be sent one by one.
    adding = insert(model).execution_options(render_nulls=True)
    for statement, batch in ((adding, new), (update(model), changed), (update(model), moved)):
        for chunk in chunked(batch):
            ctx.db.execute(statement, chunk)
    return [row.id for row in missing.values()]


def leave_out(
    ctx: ImportContext,
    model: type[SheetEnrollment | VoucherCitizen],
    missing: Iterable[int],
    *,
    replaces: ColumnElement[bool],
) -> int:
    """Stop counting the rows that a full list no longer contains, unless the user said it is not a full one.

    They are kept and count again as soon as they are back in the file. `replaces` is the part of the table
    that the file speaks for: rows that came from elsewhere stay as they are.
    """
    if not ctx.options.get(FULL_SNAPSHOT, True):
        return 0
    counted = select(func.count()).select_from(model).where(model.is_active, replaces)
    before = (ctx.db.scalar(counted) or 0) - ctx.report.new
    count = 0
    for ids in chunked(missing):
        statement = update(model).where(model.id.in_(ids), model.is_active, replaces).values(is_active=False)
        result = ctx.db.execute(statement, execution_options={"synchronize_session": False})
        count += cast(CursorResult[Any], result).rowcount
    if count > max(SMALL_LOSS, before * MAX_LOSS) and not ctx.options.get(CONFIRMED):
        raise ImportQuestion("looks_partial", missing=count, stored=before)
    return count
