"""Writing the rows of a file into the table that mirrors it: sheet rows, voucher citizens, ad spend.

Every row has a key that stays the same from file to file. Uploading a file again therefore changes nothing,
and a newer file changes only what is different in it. An importer calls `upsert` and, when its file is a
full list, `leave_out` with the rows that were missing.

The key consists of what the columns say. When a wrong column was chosen and the file is read once more with
the right one, its people get other keys, and those of the wrong reading would stand beside them for ever. So
every import notes which rows it has added, met and left out, and `History` tells the next reading of the same
file what nothing but a mistake has changed.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import ColumnElement, CursorResult, delete, exists, func, insert, select, true, update

from app.core.chunks import chunked
from app.db.base import FileText
from app.models import AdSpend, Attendance, ImportBatch, SheetEnrollment, VoucherCitizen, VoucherGroup
from app.models.enums import ImportStatus
from app.services.importers.base import CONFIRMED, ImportContext, ImportQuestion

# Question of the column wizard: is the file the whole list? Then whoever is missing from it is gone.
FULL_SNAPSHOT = "full_snapshot"
# The answer is remembered for later files. One of them may be only a part of the list, say one district:
# when more people than this would disappear at once, the user is asked again.
MAX_LOSS, SMALL_LOSS = 0.2, 5

Values = dict[str, Any]
People = type[SheetEnrollment | VoucherCitizen]
Mirror = People | type[AdSpend]


# --- What earlier imports have had ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class History:
    """What the finished imports of this kind say about the rows of one table.

    Of every file only the last reading counts. The answers of the wizard are remembered, so a wrong one has
    often read the next file, too: two wrong readings must not vouch for each other after both were corrected.
    """

    readings: frozenset[int]  # imports of this very file, perhaps with other columns
    outdated: frozenset[int]  # these, and the imports of other files that were read again since
    met: frozenset[int]  # rows that this file has had
    only_here: frozenset[int]  # those of them that came with outdated imports and that no other file has
    vouched: frozenset[int]  # rows that the last reading of another file has
    left_out: frozenset[int]  # rows that do not count because outdated imports were called complete


def history(ctx: ImportContext, table: str = "rows") -> History:
    columns = ImportBatch.id, ImportBatch.sha256, ImportBatch.options
    query = select(*columns).where(
        ImportBatch.kind == ctx.batch.kind, ImportBatch.status == ImportStatus.DONE
    )
    done = ctx.db.execute(query.order_by(ImportBatch.finished_at, ImportBatch.id)).tuples().all()
    readings = frozenset(id_ for id_, file, _ in done if file == ctx.batch.sha256)
    if not readings:
        return History(readings, readings, readings, readings, readings, readings)
    last = {file: id_ for id_, file, _ in done if file != ctx.batch.sha256}
    outdated = frozenset(id_ for id_, _, _ in done).difference(last.values())
    added: set[int] = set()
    met: set[int] = set()
    vouched: set[int] = set()
    left_out: set[int] = set()
    for id_, _, options in done:
        if id_ in readings:
            met |= _ids(options, f"{table}_met")
        if id_ in outdated:
            added |= _ids(options, f"{table}_added")
            left_out |= _ids(options, f"{table}_left")
            continue
        vouched |= _ids(options, f"{table}_met")
        left_out -= _ids(options, f"{table}_out")  # another complete list has had the last word since
    mistakes = added - vouched
    return History(
        readings=readings,
        outdated=outdated,
        met=frozenset(met),
        only_here=frozenset(met & mistakes),
        vouched=frozenset(vouched),
        left_out=frozenset(left_out - mistakes),
    )


def take_note(
    ctx: ImportContext, added: Collection[int], known: Collection[int], table: str = "rows"
) -> None:
    """Remember which rows this file has: those it has added, and all of them."""
    notes = {f"{table}_added": _ranges(added), f"{table}_met": _ranges({*added, *known})}
    ctx.batch.options = {**ctx.batch.options, **notes}


def _ranges(ids: Iterable[int]) -> list[list[int]]:
    """1, 2, 3, 7 -> [[1, 3], [7, 7]]: a long list has nearly all ids in a row."""
    ranges: list[list[int]] = []
    for id_ in sorted(ids):
        if ranges and id_ == ranges[-1][1] + 1:
            ranges[-1][1] = id_
        else:
            ranges.append([id_, id_])
    return ranges


def _ids(options: Mapping[str, Any], name: str) -> set[int]:
    return {id_ for first, last in options.get(name, ()) for id_ in range(first, last + 1)}


def added_by(ctx: ImportContext, model: type[Any], known: Collection[int]) -> set[int]:
    """Ids of the rows that this import has written, without the `known` ones, which it has only changed."""
    written = select(model.id).where(model.import_batch_id == ctx.batch.id)
    return set(ctx.db.scalars(written)).difference(known)


# --- Writing ----------------------------------------------------------------------------------------------


def upsert(
    ctx: ImportContext,
    model: Mirror,
    rows: Mapping[str, Values],
    *,
    place: Collection[str] = (),
    within: ColumnElement[bool] = true(),
) -> list[int]:
    """Add new rows, update changed ones and count them all in the report.

    `rows` maps row keys to column values, with numbers already rounded to the precision of the column. New
    rows name the same columns. A change in `place` columns alone, such as a row that moved down by a line, is
    saved but not counted as an update.

    Returns the ids of stored rows that count and that the file does not contain. Those among them that only
    an earlier reading of this file has brought are taken back here and not returned; `within` is the part of
    the table that the present reading can speak about.
    """
    earlier = history(ctx)
    if model is not AdSpend:
        _bring_back(ctx, cast(People, model), earlier.left_out)
    columns = {name: getattr(model, name) for name in sorted(set().union(*rows.values()))}
    stored = ctx.db.execute(select(model.id, model.row_key, *columns.values()))
    missing = {row.row_key: row for row in stored}
    dialect = ctx.db.get_bind().dialect
    texts = {name: column.type for name, column in columns.items() if isinstance(column.type, FileText)}
    new, changed, moved = [], [], []
    known: list[int] = []
    for key, given in rows.items():
        # As the texts will be stored: an overlong cell must not look changed in every upload.
        values = given | {
            name: kind.process_bind_param(given[name], dialect)
            for name, kind in texts.items()
            if name in given
        }
        old = missing.pop(key, None)
        if old is None:
            new.append({"row_key": key, "import_batch_id": ctx.batch.id, **values})
            continue
        known.append(old.id)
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
    take_note(ctx, added_by(ctx, model, known), known)

    gone = [row.id for row in missing.values() if getattr(row, "is_active", True)]
    only_here = earlier.only_here
    _take_back(ctx, model, [id_ for id_ in gone if id_ in only_here], within)
    return [id_ for id_ in gone if id_ not in only_here]


def _bring_back(ctx: ImportContext, model: People, ids: Collection[int]) -> None:
    """An earlier reading of this file has said that these people are gone. The present answer to "is it the
    whole list?" decides about them anew."""
    count = 0
    for chunk in chunked(ids):
        is_out = model.id.in_(chunk), model.is_active.is_(False)
        statement = update(model).where(*is_out).values(is_active=True)
        result = ctx.db.execute(statement, execution_options={"synchronize_session": False})
        count += cast(CursorResult[Any], result).rowcount
    if count and not ctx.options.get(FULL_SNAPSHOT, True):
        ctx.report.summary["brought_back"] = count


def _take_back(ctx: ImportContext, model: Mirror, ids: Collection[int], within: ColumnElement[bool]) -> None:
    """Rows of a wrong column. People stop counting as if they had left the list, and what the wrong reading
    said about their group is forgotten. Money cannot stop counting, so its rows are deleted."""
    nothing: Values = {"is_active": False} | ({"group_id": None} if model is VoucherCitizen else {})
    count = 0
    for chunk in chunked(ids):
        statement = delete(model) if model is AdSpend else update(model).values(nothing)
        result = ctx.db.execute(
            statement.where(model.id.in_(chunk), within), execution_options={"synchronize_session": False}
        )
        count += cast(CursorResult[Any], result).rowcount
    if count:
        ctx.report.summary["taken_back"] = count


def leave_out(
    ctx: ImportContext,
    model: People,
    missing: Iterable[int],
    *,
    replaces: ColumnElement[bool],
) -> dict[str, int | bool]:
    """Stop counting the rows that a full list no longer contains, unless the user said it is not a full one.

    They are kept and count again as soon as they are back in the file. `replaces` is the part of the table
    that the file speaks for: rows that came from elsewhere stay as they are.

    Returns for the result how the list was read, and two counters: `left_out`, and `not_in_file` for those
    who still count because it is said to be only a part. The answer is remembered, so without these nobody
    would notice that a list which is always taken for a part never lets anybody go.
    """
    if ctx.report.total == ctx.report.failed:
        return {}  # nothing usable: importers/service.py refuses the file, there is nothing to ask
    gone: list[int] = []
    for ids in chunked(missing):
        gone += ctx.db.scalars(select(model.id).where(model.id.in_(ids), model.is_active, replaces))
    if not ctx.options.get(FULL_SNAPSHOT, True):
        return {"is_part": True, "left_out": 0, "not_in_file": len(gone)}
    counted = select(func.count()).select_from(model).where(model.is_active, replaces)
    before = (ctx.db.scalar(counted) or 0) - ctx.report.new
    if len(gone) > max(SMALL_LOSS, before * MAX_LOSS) and not ctx.options.get(CONFIRMED):
        raise ImportQuestion("looks_partial", missing=len(gone), stored=before)
    for ids in chunked(gone):
        statement = update(model).where(model.id.in_(ids)).values(is_active=False)
        ctx.db.execute(statement, execution_options={"synchronize_session": False})
    # A CSV file does not speak for the sheets of a workbook, so not everybody who is out is out of this list.
    out = ctx.db.scalars(select(model.id).where(model.is_active.is_(False), replaces))
    ctx.batch.options = {**ctx.batch.options, "rows_left": _ranges(gone), "rows_out": _ranges(out)}
    return {"is_part": False, "left_out": len(gone), "not_in_file": 0}


def close_wrong_groups(ctx: ImportContext, added: Collection[int], named: Collection[int]) -> None:
    """Remember the groups of this file: those that it has opened and all that it names. Delete those that a
    wrong column has opened: no file names them any more, and nobody is in them."""
    only_here = history(ctx, "groups").only_here
    take_note(ctx, added, named, "groups")
    for ids in chunked(only_here.difference(named)):
        statement = delete(VoucherGroup).where(
            VoucherGroup.id.in_(ids),
            ~exists().where(VoucherCitizen.group_id == VoucherGroup.id, VoucherCitizen.is_active),
            ~exists().where(Attendance.group_id == VoucherGroup.id),
        )
        ctx.db.execute(statement, execution_options={"synchronize_session": False})
