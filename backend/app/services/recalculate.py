"""Brings stored results in line with the settings after the owner has changed something (TZ 4.3, 4.4).

Imports recognise texts and count with the dictionaries and settings of their day. Every row also keeps what
the source had written, so whatever depends on a changed setting can be computed again, by the functions of
the imports themselves. The result is the same as if the files were imported with the new settings.

    request()   part of the change: notes in the database which results no longer fit
    run()       the background job: takes up everything noted so far, in one transaction

Until that transaction ends all pages show the old numbers, never a mixture. When it fails or the server
stops, the numbers stay old, the note stays, and `State` tells the page to offer a new start.

Some things only the next upload of the file can do: read messages that were no card, find the group of
citizens who did not count as ours, and join two rows that were told apart because of their courses.
"""

from __future__ import annotations

import logging
import secrets
import threading
import traceback
from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from functools import cache
from typing import Any

from pydantic import BaseModel
from sqlalchemy import Row, Select, select, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session, sessionmaker

from app.core.chunks import SQL_CHUNK
from app.core.clock import utc_now
from app.models import (
    AdSpend,
    Course,
    District,
    ImportBatch,
    Lead,
    LeadEvent,
    Setting,
    SheetEnrollment,
    VoucherCitizen,
    VoucherGroup,
)
from app.models.enums import CitizenOrigin, EventKind, ImportKind, SourceCode
from app.services.app_settings import AppSettings, load_settings
from app.services.dictionaries import GENERIC_MARK, Dictionaries, OperatorIndex, load_dictionaries
from app.services.duplicates import link_duplicates
from app.services.importers.service import exclude_other_processes, exclusive
from app.services.leads_card import guess_source, parse_card, place_words
from app.services.leads_state import refresh_leads
from app.services.leads_writer import LeadDraft, LeadWriter
from app.services.matching import recompute_matches
from app.services.metrics.daily import rebuild_daily
from app.services.normalize import (
    COURSE_NOISE,
    DISTRICT_NOISE,
    DictEntry,
    DictionaryIndex,
    normalize_text,
)

logger = logging.getLogger(__name__)

# The state lives beside the settings, under a key that `load_settings` does not read.
STATE_KEY = "recalculation"

# Jobs live in the memory of the process: nobody finishes what another process has promised or begun.
_PROCESS = secrets.token_hex(8)
_is_working = threading.Event()
_next_in_line = threading.Lock()


class Change(StrEnum):
    """What the owner can change so that stored results no longer fit."""

    COURSES = "courses"
    DISTRICTS = "districts"
    OPERATORS = "operators"
    INSTITUTIONS = "institutions"  # the names of our own centre
    # Sections of the settings:
    CARDS = "cards"
    STATUS_MAP = "status_map"
    WORK = "work"
    MATCHING = "matching"


class Status(StrEnum):
    IDLE = "idle"  # the numbers fit the settings
    WAITING = "waiting"  # for the import or the recalculation before it
    RUNNING = "running"
    FAILED = "failed"  # the numbers are older than the changes, and nobody is working on it


# --- State ------------------------------------------------------------------------------------------------


class State(BaseModel):
    """Changes that the numbers do not show yet, and how the last job went."""

    pending: list[Change] = []  # no job has taken them up
    running: list[Change] = []
    process: str = ""  # the one that has promised to do it
    started_at: datetime | None = None
    finished_at: datetime | None = None  # of the last job that succeeded
    failure: str | None = None

    @property
    def changes(self) -> list[Change]:
        return sorted({*self.running, *self.pending})

    @property
    def error(self) -> str | None:
        """Why the changes will not appear by themselves: "internal", or "interrupted" by a restart."""
        if not self.changes:
            return None
        is_abandoned = self.process != _PROCESS or (self.running and not _is_working.is_set())
        return "interrupted" if is_abandoned else self.failure

    @property
    def status(self) -> Status:
        if not self.changes:
            return Status.IDLE
        if self.error:
            return Status.FAILED
        return Status.RUNNING if self.running else Status.WAITING


def read_state(db: Session) -> State:
    row = db.get(Setting, STATE_KEY, populate_existing=True)
    return State.model_validate(row.value) if row else State()


def request(db: Session, *changes: Change) -> None:
    """Note that results no longer fit. The caller commits this with the change itself, then starts `run`.

    The row of the state is locked last. A running job holds locks on courses and operators that a change may
    have to wait for, and it needs the state to finish: locked the other way round, both would wait for ever.
    """
    db.flush()
    row, state = _reserve_state(db)
    if not _is_working.is_set():  # what is marked as running was cut off by a restart
        state.pending, state.running = state.changes, []
    state.pending = sorted({*state.pending, *changes})
    state.process, state.failure = _PROCESS, None
    row.value = state.model_dump(mode="json")


def _reserve_state(db: Session) -> tuple[Setting, State]:
    """The state for changing it: others wait until the end of this transaction."""

    def locked() -> Setting | None:
        return db.get(Setting, STATE_KEY, with_for_update=True, populate_existing=True)

    row = locked()
    if row is None:  # the very first change; another one may be made at the same moment
        insert = postgresql.insert if db.get_bind().dialect.name == "postgresql" else sqlite.insert
        db.execute(insert(Setting).values(key=STATE_KEY, value={}).on_conflict_do_nothing())
        row = locked()
    assert row
    return row, State.model_validate(row.value)


# --- The job ----------------------------------------------------------------------------------------------


def run(sessions: sessionmaker[Session]) -> None:
    """Do everything that was requested. A failure is written into the state, not raised.

    Ten quick changes do not make ten runs. The first one starts a run at once; while it lasts, a single job
    waits in line and then takes up all the others together.
    """
    if not _next_in_line.acquire(blocking=False):
        return  # the job in line has not read the requests yet, it will find ours, too
    with exclusive():
        _next_in_line.release()
        _is_working.set()
        try:
            with sessions() as db:
                _run(db)
        finally:
            _is_working.clear()


def _run(db: Session) -> None:
    row, state = _reserve_state(db)
    changes = state.changes
    if not changes:
        return
    state.running, state.pending = changes, []
    state.process, state.started_at, state.failure = _PROCESS, utc_now(), None
    row.value = state.model_dump(mode="json")
    db.commit()
    try:
        exclude_other_processes(db)
        recompute(db, changes)
        row, state = _reserve_state(db)
        state.running, state.finished_at = [], utc_now()
    except Exception as error:
        db.rollback()
        # Where the program failed, without the message: it may quote names and phones.
        places = "".join(traceback.format_tb(error.__traceback__))
        logger.error("Recalculation failed with %s\n%s", type(error).__name__, places)
        row, state = _reserve_state(db)
        state.pending, state.running, state.failure = state.changes, [], "internal"
    row.value = state.model_dump(mode="json")
    db.commit()


def recompute(db: Session, changes: Collection[Change]) -> None:
    """Compute anew whatever depends on these changes, each result after those it is made of.

    The caller commits. Matches are looked up again only for the people who have changed, unless the rules or
    our citizens themselves are different: then for everybody.
    """
    settings, lookup, changed = load_settings(db), Lookup(db), set(changes)
    leads: set[int] = set()
    sheet_rows: list[int] = []
    citizens: list[int] = []
    if changed & {Change.COURSES, Change.DISTRICTS, Change.CARDS}:
        leads = _read_cards(db, lookup, settings)
    if changed & {Change.COURSES, Change.DISTRICTS}:
        leads.update(_look_up_given_leads(db, lookup))
    if changed & {Change.COURSES, Change.DISTRICTS, Change.INSTITUTIONS}:
        citizens = _look_up_citizens(db, lookup)
    if Change.COURSES in changed:
        sheet_rows = _look_up_sheet_rows(db, lookup)
        _look_up_adverts(db, lookup)
    if changed & {Change.OPERATORS, Change.STATUS_MAP}:
        _read_events(db, lookup, settings)
    if changed & {Change.OPERATORS, Change.STATUS_MAP, Change.WORK}:
        refresh_leads(db, settings)
    link_duplicates(db, leads)
    if Change.MATCHING in changed or (citizens and changed & {Change.COURSES, Change.INSTITUTIONS}):
        recompute_matches(db, settings.matching)
    else:
        recompute_matches(db, settings.matching, lead_ids=leads, sheet_ids=sheet_rows)
    rebuild_daily(db, settings)


# --- Dictionaries for rows that were recognised before ----------------------------------------------------


def spellings(entry: Course | District) -> tuple[str, ...]:
    """Every text that stands for an entry."""
    cyrillic = (entry.name_cyr,) if isinstance(entry, District) and entry.name_cyr else ()
    return (entry.name, *cyrillic, *entry.aliases)


class Lookup:
    """The dictionaries, for rows that may have an entry which is switched off by now.

    New data knows only active entries. A row that already has another one keeps it: switching a course off
    must not change old reports. Only when an active entry takes over the very same spelling, as when two
    courses are put together, do the rows follow the spelling.
    """

    def __init__(self, db: Session) -> None:
        self.current = load_dictionaries(db)
        self._courses = db.scalars(select(Course).order_by(Course.id)).all()
        self._districts = db.scalars(select(District).order_by(District.id)).all()
        self.former_courses = frozenset(row.id for row in self._courses if not row.is_active)
        self.former_districts = frozenset(row.id for row in self._districts if not row.is_active)
        self._extended = cache(self._extend)

    def knowing(
        self, course_ids: Iterable[int | None] = (), district_ids: Iterable[int | None] = ()
    ) -> Dictionaries:
        """The dictionaries for a row that has these entries."""
        courses = self.former_courses.intersection(course_ids)
        districts = self.former_districts.intersection(district_ids)
        return self._extended(courses, districts) if courses or districts else self.current

    def _extend(self, courses: frozenset[int], districts: frozenset[int]) -> Dictionaries:
        # The same two indexes as in `load_dictionaries`, only with more entries.
        return replace(
            self.current,
            courses=DictionaryIndex(_entries(self._courses, courses), COURSE_NOISE, strict=True),
            districts=DictionaryIndex(_entries(self._districts, districts), DISTRICT_NOISE),
        )


def _entries(rows: Sequence[Course] | Sequence[District], former: Collection[int]) -> Iterator[DictEntry]:
    """Active entries, and chosen former ones without the spellings that belong to an active entry now."""
    taken = {normalize_text(text) for row in rows if row.is_active for text in spellings(row)}
    for row in rows:
        if row.is_active or row.id in former:
            own = [text for text in spellings(row) if row.is_active or normalize_text(text) not in taken]
            yield DictEntry(row.id, "", tuple(own), is_fallback=GENERIC_MARK in row.name)


# --- Leads ------------------------------------------------------------------------------------------------


def _read_cards(db: Session, lookup: Lookup, settings: AppSettings) -> set[int]:
    """Read the card of every imported lead again, as an import would. Returns the leads that have changed.

    The course text found at that time is not enough: in "Malika, 00 111 22 33, massaj" only the dictionary
    tells which word is a course and which one a name.

    A source that was unknown is guessed again. A known one stays: it may be the user's own answer at the
    upload, or come from the signature of the post, which is not stored.
    """
    batches = select(ImportBatch.id, ImportBatch.options).where(ImportBatch.kind == ImportKind.TELEGRAM)
    source_given = {batch_id for batch_id, options in db.execute(batches) if options.get("source")}
    sources = {source_id: code for code, source_id in lookup.current.sources.items()}
    query = select(
        Lead.id,
        Lead.external_id,
        Lead.thread_external_id,
        Lead.received_at,
        Lead.raw_text,
        Lead.source_id,
        Lead.course_id,
        Lead.extra_course_ids,
        Lead.district_id,
        Lead.import_batch_id,
    ).where(Lead.import_batch_id.is_not(None))
    changed: set[int] = set()
    for rows in _in_chunks(db, query, Lead):
        writers: dict[tuple[int, int], LeadWriter] = {}  # by import and by what the lead knows
        drafts: defaultdict[tuple[int, int], list[LeadDraft]] = defaultdict(list)
        for row in rows:
            known = lookup.knowing((row.course_id, *row.extra_course_ids), (row.district_id,))
            source = sources[row.source_id]
            if source == SourceCode.OTHER and row.import_batch_id not in source_given:
                source = guess_source(row.raw_text, formats=settings.cards)
            card = place_words(parse_card(row.raw_text, settings.cards), known.courses, known.districts)
            key = row.import_batch_id, id(known)
            if key not in writers:
                writers[key] = LeadWriter(db, known, settings, row.import_batch_id)
            drafts[key].append(
                LeadDraft.from_card(
                    card,
                    external_id=row.external_id,
                    thread_external_id=row.thread_external_id,
                    received_at=row.received_at,
                    raw_text=row.raw_text,
                    source=source,
                )
            )
        for key, writer in writers.items():
            writer.upsert_leads(drafts[key])
            changed |= writer.touched
    return changed


def _look_up_given_leads(db: Session, lookup: Lookup) -> list[int]:
    """Leads that did not come from a file. Their fields may have been given ready-made by a bot, which knows
    better than the text of the card, so the stored course and district are only looked up again."""
    query = select(
        Lead.id,
        Lead.raw_course,
        Lead.course_id,
        Lead.extra_course_ids,
        Lead.raw_district,
        Lead.district_id,
    )

    def values(row: Row[Any]) -> Values:
        known = lookup.knowing((row.course_id, *row.extra_course_ids), (row.district_id,))
        district_id = known.districts.find(row.raw_district) if row.raw_district else row.district_id
        return {**_courses_of(row, known), "district_id": district_id}

    return _rewrite(db, Lead, query.where(Lead.import_batch_id.is_(None)), values)


def _read_events(db: Session, lookup: Lookup, settings: AppSettings) -> None:
    """Who set every reaction or wrote every comment, and which status a reaction stands for."""
    writer = LeadWriter(db, lookup.current, settings)
    query = select(
        LeadEvent.id,
        LeadEvent.kind,
        LeadEvent.emoji,
        LeadEvent.raw_actor,
        LeadEvent.raw_actor_id,
        LeadEvent.status_code,
        LeadEvent.operator_id,
    )

    def values(row: Row[Any]) -> Values:
        actor = Actor(row.raw_actor, row.raw_actor_id)
        return {
            "status_code": writer.status_of(row.emoji) if row.kind == EventKind.REACTION else None,
            "operator_id": actor.find(lookup.current.operators) if actor.is_known else row.operator_id,
        }

    _rewrite(db, LeadEvent, query, values)
    nameless = select(LeadEvent.lead_id).where(
        LeadEvent.kind == EventKind.REACTION, LeadEvent.raw_actor.is_(None), LeadEvent.raw_actor_id.is_(None)
    )
    writer.touched.update(db.scalars(nameless.distinct()))
    writer.infer_operators()


@dataclass(frozen=True, slots=True)
class Actor:
    """Who left a reaction or a comment, in the words of the source."""

    name: str | None  # displayed name or @username
    id: str | None

    @property
    def is_known(self) -> bool:
        """False for reactions that the source shows without a name."""
        return bool(self.name or self.id)

    @property
    def telegram_id(self) -> int | None:
        """The personal id. Channels and groups, for which anybody can write, have another kind of id."""
        number = int(self.id) if self.id and self.id.isdecimal() else 0
        return number if 0 < number < 2**52 else None

    @property
    def username(self) -> str | None:
        return self.name if self.name and self.name.startswith("@") else None

    def find(self, operators: OperatorIndex) -> int | None:
        return operators.find(telegram_id=self.telegram_id, username=self.username, name=self.name)


# --- Other tables -----------------------------------------------------------------------------------------

Values = dict[str, Any]


def _look_up_sheet_rows(db: Session, lookup: Lookup) -> list[int]:
    query = select(
        SheetEnrollment.id,
        SheetEnrollment.raw_course,
        SheetEnrollment.course_id,
        SheetEnrollment.extra_course_ids,
    )

    def values(row: Row[Any]) -> Values:
        return _courses_of(row, lookup.knowing((row.course_id, *row.extra_course_ids)))

    return _rewrite(db, SheetEnrollment, query, values)


def _courses_of(row: Row[Any], known: Dictionaries) -> Values:
    """Where nothing is written there is nothing to look up, and the value stays. So it is in all tables."""
    if not row.raw_course:
        return {"course_id": row.course_id, "extra_course_ids": row.extra_course_ids}
    ids = known.courses.find_all(row.raw_course).ids
    return {"course_id": ids[0] if ids else None, "extra_course_ids": list(ids[1:])}


def _look_up_citizens(db: Session, lookup: Lookup) -> list[int]:
    """Course, district and institution of everybody in the voucher system, and the courses of the groups.

    The importers fill a group from its students, and students known only from attendance from their group.
    Hence the order.
    """
    changed = _look_up_origin(db, lookup, CitizenOrigin.VOUCHER, {})
    return changed + _look_up_origin(db, lookup, CitizenOrigin.ATTENDANCE, _look_up_groups(db, lookup))


# (group, course it had before) -> course it has now
Moves = Mapping[tuple[int | None, int | None], int | None]


def _look_up_origin(db: Session, lookup: Lookup, origin: CitizenOrigin, moves: Moves) -> list[int]:
    batches = select(ImportBatch.id, ImportBatch.summary).where(ImportBatch.kind == ImportKind.VOUCHER)
    # The user has said about these files that they hold nobody but our own citizens.
    all_ours = {batch_id for batch_id, summary in db.execute(batches) if summary.get("all_ours")}
    query = select(
        VoucherCitizen.id,
        VoucherCitizen.raw_direction,
        VoucherCitizen.course_id,
        VoucherCitizen.raw_district,
        VoucherCitizen.district_id,
        VoucherCitizen.institution,
        VoucherCitizen.is_ours,
        VoucherCitizen.group_id,
        VoucherCitizen.import_batch_id,
    )

    def values(row: Row[Any]) -> Values:
        known = lookup.knowing((row.course_id,), (row.district_id,))
        course_id, district_id, is_ours = row.course_id, row.district_id, row.is_ours
        if row.raw_direction:
            course_id = known.courses.find(row.raw_direction) or moves.get((row.group_id, row.course_id))
        if row.raw_district:
            district_id = known.districts.find(row.raw_district)
        if row.institution and row.import_batch_id not in all_ours:
            is_ours = known.institutions.is_ours(row.institution)
        return {"course_id": course_id, "district_id": district_id, "is_ours": is_ours}

    return _rewrite(db, VoucherCitizen, query.where(VoucherCitizen.origin == origin), values)


def _look_up_groups(db: Session, lookup: Lookup) -> Moves:
    """The course of a group: from its own direction or, when nobody knows that text, from its students."""
    studied: defaultdict[int | None, list[int]] = defaultdict(list)
    students = select(VoucherCitizen.group_id, VoucherCitizen.course_id).where(
        VoucherCitizen.origin == CitizenOrigin.VOUCHER,
        VoucherCitizen.is_ours,
        VoucherCitizen.group_id.is_not(None),
        VoucherCitizen.course_id.is_not(None),
    )
    for group_id, course_id in db.execute(students.order_by(VoucherCitizen.id)):
        studied[group_id].append(course_id)
    moves: dict[tuple[int | None, int | None], int | None] = {}
    for group in db.scalars(select(VoucherGroup).where(VoucherGroup.raw_direction.is_not(None))):
        before, courses = group.course_id, studied[group.id]
        found = lookup.knowing((before,)).courses.find(group.raw_direction)
        group.course_id = found or (before if before in courses else next(iter(courses), None))
        moves[group.id, before] = group.course_id
    db.flush()
    return moves


def _look_up_adverts(db: Session, lookup: Lookup) -> None:
    query = select(AdSpend.id, AdSpend.campaign, AdSpend.ad_set, AdSpend.course_id)

    def values(row: Row[Any]) -> Values:
        courses = lookup.knowing((row.course_id,)).courses
        return {"course_id": advertised_course(courses, row.campaign, row.ad_set)}

    _rewrite(db, AdSpend, query, values)


def advertised_course(courses: DictionaryIndex, campaign: str, ad_set: str | None) -> int | None:
    """The course in the name of an ad set or else of its campaign; None when a name holds several."""
    for name in (ad_set, campaign):
        ids = courses.find_all(name).ids
        if len(ids) == 1:
            return ids[0]
    return None


# --- Reading and writing in portions ----------------------------------------------------------------------

Table = type[Lead] | type[LeadEvent] | type[SheetEnrollment] | type[VoucherCitizen] | type[AdSpend]


def _in_chunks(db: Session, query: Select[Any], table: Table) -> Iterator[Sequence[Row[Any]]]:
    """Rows of a table by id, so that a portion can be changed before the next one is read."""
    last_id = 0
    while rows := db.execute(query.where(table.id > last_id).order_by(table.id).limit(SQL_CHUNK)).all():
        yield rows
        last_id = rows[-1].id


def _rewrite(
    db: Session, table: Table, query: Select[Any], values: Callable[[Row[Any]], Values]
) -> list[int]:
    """Save `values` of every row that has other ones now. Returns the ids of these rows."""
    changed: list[int] = []
    for rows in _in_chunks(db, query, table):
        changes = []
        for row in rows:
            new = values(row)
            if any(getattr(row, name) != value for name, value in new.items()):
                changes.append({"id": row.id, **new})
        if changes:
            db.execute(update(table), changes)
        changed += [change["id"] for change in changes]
    return changed
