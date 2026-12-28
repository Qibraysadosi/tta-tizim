"""Edits of the settings page: courses, districts, operators, the centre, unrecognised texts (TZ 4.4, 4.8).

Entries are never deleted, because old leads refer to them; one that is no longer needed is switched off. A
spelling has a single owner among the active entries: if two of them had it, the text would identify neither,
and nobody would see why it is not recognised any more.

Functions change the current transaction, write the audit trail and request the recalculation. The caller
begins with `wait_for_other_edits`, commits and starts services/recalculate.py. Refusals are `ApiError`s.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Collection, Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from itertools import chain, count
from typing import Any, NamedTuple, TypeVar, cast

from fastapi import Request
from pydantic import BaseModel
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.api.errors import ApiError
from app.core.clock import local_day
from app.models import (
    Course,
    District,
    Lead,
    LeadEvent,
    Operator,
    Organization,
    SheetEnrollment,
    User,
    VoucherCitizen,
    VoucherGroup,
)
from app.models.enums import Role
from app.schemas.dictionaries import (
    MAX_SPELLING,
    USERNAME,
    AssignOperator,
    AssignText,
    CourseCreate,
    CourseUpdate,
    DistrictCreate,
    DistrictUpdate,
    OperatorCreate,
    OperatorUpdate,
    OrganizationUpdate,
    UnrecognizedKind,
)
from app.schemas.users import UserUpdate
from app.services import audit, recalculate, users
from app.services.dictionaries import GENERIC_MARK, clean_username, load_dictionaries
from app.services.lead_queries import hide_phones
from app.services.metrics.filters import Filters, lead_conditions
from app.services.normalize import DictionaryIndex, normalize_text
from app.services.recalculate import Actor, Change

Values = dict[str, Any]
Entry = Course | District | Operator | Organization
EntryT = TypeVar("EntryT", bound=Entry)


@dataclass(frozen=True, slots=True)
class _Kind:
    """In what the dictionaries differ."""

    label: str  # in the audit trail
    change: Change
    names: tuple[str, ...]  # columns that hold a spelling, besides `aliases`; the first is the name itself
    neutral: frozenset[str] = frozenset()  # columns that no stored result depends on


_KINDS: dict[type[Entry], _Kind] = {
    Course: _Kind("course", Change.COURSES, ("name",), frozenset({"sort_order"})),
    District: _Kind("district", Change.DISTRICTS, ("name", "name_cyr"), frozenset({"sort_order", "region"})),
    # The work of an operator who has left stays in the reports, so nothing changes with `is_active`.
    Operator: _Kind("operator", Change.OPERATORS, ("display_name",), frozenset({"is_active"})),
    Organization: _Kind("organization", Change.INSTITUTIONS, ("name", "short_name")),
}
# An open account of the panel that is good for nothing but the work of an operator.
OPERATOR_ACCOUNT: ColumnElement[bool] = User.is_active & (User.role == Role.OPERATOR)
EDIT_LOCK = 4_090_002  # beside that of the imports


def wait_for_other_edits(db: Session) -> None:
    """Edits are made one after another, each on what the one before has left. A double tap on "add" must not
    create two operators of the same name, and of two spellings added at once none may get lost.

    The lock ends together with the transaction. SQLite, used for local work only, has none.
    """
    if db.get_bind().dialect.name == "postgresql":
        db.execute(select(func.pg_advisory_xact_lock(EDIT_LOCK)))


# --- Courses and districts --------------------------------------------------------------------------------


def create_course(
    db: Session, data: CourseCreate, *, actor: User | None = None, request: Request | None = None
) -> Course:
    own = {"code": _new_code(db, Course, data.name), "sort_order": _place(db, Course, data.sort_order)}
    return _create(db, Course(**data.model_dump() | own), actor, request)


def update_course(
    db: Session,
    course_id: int,
    data: CourseUpdate,
    *,
    actor: User | None = None,
    request: Request | None = None,
) -> Course:
    """Leads that already have a course keep it when it is switched off, see `recalculate.Lookup`."""
    return _update(db, _get(db, Course, course_id), _sent(data), actor, request)


def create_district(
    db: Session, data: DistrictCreate, *, actor: User | None = None, request: Request | None = None
) -> District:
    code = _new_code(db, District, f"{data.region} {data.name}")
    own = {"code": code, "sort_order": _place(db, District, data.sort_order)}
    return _create(db, District(**data.model_dump() | own), actor, request)


def update_district(
    db: Session,
    district_id: int,
    data: DistrictUpdate,
    *,
    actor: User | None = None,
    request: Request | None = None,
) -> District:
    """As for courses. A generic entry, "Samarqand viloyati (tuman ko'rsatilmagan)", has to keep these words:
    they make it give way to a real district, otherwise "Samarqand viloyati, Urgut" would name two of them."""
    district, values = _get(db, District, district_id), _sent(data)
    if GENERIC_MARK in district.name and GENERIC_MARK not in values.get("name", district.name):
        raise ApiError(409, "district_is_generic", words=GENERIC_MARK)
    return _update(db, district, values, actor, request)


def _new_code(db: Session, model: type[Course] | type[District], text: str) -> str:
    """The key of an entry that never changes, made from its first name: "suniy-intellekt"."""
    base = normalize_text(text).replace(" ", "-")[: model.code.type.length - 5].strip("-")
    taken = set(db.scalars(select(model.code)))
    codes = (f"{base}-{number}" if number > 1 else base for number in count(1))
    return next(code for code in codes if code not in taken)


def _place(db: Session, model: type[Course] | type[District], wanted: int | None) -> int:
    """A new entry stands after all others unless the user has said where."""
    return (db.scalar(select(func.max(model.sort_order))) or 0) + 10 if wanted is None else wanted


# --- Operators and the centre -----------------------------------------------------------------------------


def create_operator(
    db: Session, data: OperatorCreate, *, actor: User | None = None, request: Request | None = None
) -> Operator:
    operator = Operator(**data.model_dump())
    _refuse_taken_account(db, operator, data.telegram_id, data.telegram_username)
    return _create(db, operator, actor, request)


def update_operator(
    db: Session,
    operator_id: int,
    data: OperatorUpdate,
    *,
    actor: User | None = None,
    request: Request | None = None,
) -> Operator:
    """Whoever has left must not see the leads any more: switching an operator off also closes the operator's
    account of the panel and ends its sessions. A manager who takes calls, too, keeps the account. Switching
    the operator on again opens nothing, that is decided among the users."""
    operator = _get(db, Operator, operator_id)
    values = _sent(data, removable=("telegram_id", "telegram_username"))
    _refuse_taken_account(db, operator, values.get("telegram_id"), values.get("telegram_username"))
    if values.get("is_active") is False:
        accounts = select(User.id).where(User.operator_id == operator.id, OPERATOR_ACCOUNT)
        for user_id in db.scalars(accounts).all():
            users.update_user(db, user_id, UserUpdate(is_active=False), actor=actor, request=request)
    return _update(db, operator, values, actor, request)


def operators_with_account(db: Session) -> set[int | None]:
    return set(db.scalars(select(User.operator_id).where(OPERATOR_ACCOUNT)))


def _refuse_taken_account(db: Session, own: Operator, telegram_id: int | None, username: str | None) -> None:
    """A Telegram account belongs to one operator."""
    for column, value in ((Operator.telegram_id, telegram_id), (Operator.telegram_username, username)):
        other = db.scalar(select(Operator).where(column == value)) if value is not None else None
        if other and other is not own:
            raise ApiError(409, f"{column.key}_taken", id=other.id, name=other.display_name)


def update_organization(
    db: Session,
    organization_id: int,
    data: OrganizationUpdate,
    *,
    actor: User | None = None,
    request: Request | None = None,
) -> Organization:
    """The names decide which citizens of the voucher list are ours.

    Citizens who become ours by a new name have no group yet, because the groups of other centres are not
    read from the file. They get it when the voucher list is uploaded again.
    """
    return _update(db, _get(db, Organization, organization_id), _sent(data), actor, request)


# --- What all of them share -------------------------------------------------------------------------------


def _get(db: Session, model: type[EntryT], entry_id: int) -> EntryT:
    entry = db.get(model, entry_id)
    if entry is None:
        raise ApiError(404, "not_found")
    return entry


def _sent(data: BaseModel, removable: Collection[str] = ()) -> Values:
    """The fields that a request wants to change. Null is a value only for the removable ones."""
    sent = data.model_dump(exclude_unset=True)
    return {name: value for name, value in sent.items() if value is not None or name in removable}


def _create(db: Session, entry: EntryT, actor: User | None, request: Request | None) -> EntryT:
    _refuse_unusable(db, entry, _texts(entry))
    db.add(entry)
    db.flush()
    values = {name: value for name, value in _columns(entry).items() if name not in ("id", "created_at")}
    _record(db, entry, "created", actor, request, values=values)
    recalculate.request(db, _kind(entry).change)
    return entry


def _update(
    db: Session, entry: EntryT, values: Values, actor: User | None, request: Request | None
) -> EntryT:
    """Set the values that differ, write them into the trail and request what has to be computed again."""
    values = _with_former_names(entry, values)
    before = _columns(entry)
    changed = {name: value for name, value in values.items() if value != before[name]}
    if not changed:
        return entry
    # Only what is new has to be checked, or everything when the entry comes back into use.
    checked = set() if changed.get("is_active") else {normalize_text(text) for text in _texts(entry)}
    planned = type(entry)(**before | changed)  # never becomes a part of the session
    _refuse_unusable(db, planned, [text for text in _texts(planned) if normalize_text(text) not in checked])
    for name, value in changed.items():
        setattr(entry, name, value)
    changes = {name: _difference(before[name], value) for name, value in changed.items()}
    _record(db, entry, "updated", actor, request, changes=changes)
    if changed.keys() - _kind(entry).neutral:
        recalculate.request(db, _kind(entry).change)
    return entry


def _columns(entry: Entry) -> Values:
    return {column.key: getattr(entry, column.key) for column in entry.__table__.columns}


def _kind(entry: Entry) -> _Kind:
    return _KINDS[type(entry)]


def _texts(entry: Entry) -> list[str]:
    """Every spelling of an entry."""
    names = (getattr(entry, name) for name in _kind(entry).names)
    return [text for text in (*names, *entry.aliases) if text]


def _name(entry: Entry) -> str:
    name: str = getattr(entry, _kind(entry).names[0])
    return name


def _with_former_names(entry: Entry, values: Values) -> Values:
    """An entry with a new name stays known by the old one, because that is what the old leads say. Whoever
    really wants to forget it can take it out of the list afterwards."""
    names = _kind(entry).names
    aliases = values.get("aliases", entry.aliases)
    spelled = [*(values.get(name, getattr(entry, name)) for name in names), *aliases]
    known = {"", *map(normalize_text, spelled)}
    former = [text for name in names if normalize_text(text := getattr(entry, name)) not in known]
    return values | {"aliases": [*aliases, *former]} if former else values


def _refuse_unusable(db: Session, entry: Entry, texts: Iterable[str]) -> None:
    """New spellings must be readable and must not belong to another entry.

    An entry that is switched off protects only its name, so that nobody creates it a second time. Its
    spellings may be taken over: that is how two entries are put together.
    """
    wanted: dict[str, str] = {}
    for text in texts:
        if not normalize_text(text):  # nothing but signs, or an alphabet that we cannot read
            raise ApiError(422, "spelling_unreadable", spelling=text)
        wanted.setdefault(normalize_text(text), text)
    others = select(type(entry)).where(type(entry).id != (entry.id or 0))  # a new one has no id yet
    for other in cast("Iterable[Entry]", db.scalars(others)):
        taken = set(map(normalize_text, _texts(other)))
        if not (_is_recognised(entry) and _is_recognised(other)):
            taken = {normalize_text(_name(other))} & {normalize_text(_name(entry))}
        if shared := sorted(taken & wanted.keys()):
            raise ApiError(
                409,
                "spelling_taken",
                spelling=wanted[shared[0]],
                id=other.id,
                name=_name(other),
                is_active=getattr(other, "is_active", True),
            )


def _is_recognised(entry: Entry) -> bool:
    """Do texts lead to this entry and to no other? Operators who have left still count. Two names of our own
    centre do not compete: whatever has any of them is ours."""
    return isinstance(entry, Operator) or (isinstance(entry, Course | District) and entry.is_active)


def _difference(before: Any, after: Any) -> Values:
    if not isinstance(after, list):
        return {"from": before, "to": after}
    return {
        "added": [text for text in after if text not in before],
        "removed": [text for text in before if text not in after],
    }


def _record(
    db: Session, entry: Entry, what: str, actor: User | None, request: Request | None, **detail: Values
) -> None:
    label = _kind(entry).label
    audit.record(
        db,
        f"{label}_{what}",
        user=actor,
        request=request,
        object_type=label,
        object_id=entry.id,
        name=_name(entry),
        **detail,
    )


# --- What nobody recognised -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class UnknownText:
    """All spellings of one text, or all names of one person, that the dictionaries do not know."""

    key: str  # stands for them in a request; says nothing about the text itself
    text: str
    count: int
    last_day: date
    person: Actor | None


class _Sighting(NamedTuple):
    identity: str  # the same for all spellings of one text
    text: str
    rows: int
    last_day: date
    person: Actor | None = None


def unrecognized(db: Session, kind: UnrecognizedKind) -> list[UnknownText]:
    """Texts that the dictionaries, as they are at this moment, do not know; the most frequent first.

    Left out are texts of an entry that is switched off, because the owner knows them, and texts that name
    nothing ("bepul kurs", "-"), because no entry could claim them.
    """
    sightings: defaultdict[str, list[_Sighting]] = defaultdict(list)
    for sighting in _SOURCES[kind](db):
        if sighting.identity and _is_listed(sighting.text):
            sightings[sighting.identity].append(sighting)
    texts = []
    for identity, same in sightings.items():
        latest = max(same, key=lambda sighting: (sighting.last_day, sighting.rows, sighting.text))
        key = hashlib.sha256(identity.encode()).hexdigest()[:16]
        total = sum(sighting.rows for sighting in same)
        texts.append(UnknownText(key, latest.text, total, latest.last_day, latest.person))
    return sorted(texts, key=lambda text: (-text.count, -text.last_day.toordinal(), text.text))


def leads_with_unknown_course(db: Session, filters: Filters) -> int:
    """Leads of a period whose course is not known because of a text that `unrecognized` lists. The others
    name nothing ("bepul kurs"), so the settings page could not help with them.
    """
    courses = load_dictionaries(db).courses
    query = select(Lead.raw_course, func.count()).where(*lead_conditions(filters), Lead.course_id.is_(None))
    return sum(
        number
        for text, number in db.execute(query.group_by(Lead.raw_course))
        if text and any(_is_listed(part) for part in _unknown_parts(courses, text))
    )


Written = tuple[str, int, date]  # a text, the number of rows that have it, the last day one of them came


def _unknown_courses(db: Session) -> Iterator[_Sighting]:
    """One field may name several courses, so its unknown parts are counted one by one."""
    courses = load_dictionaries(db).courses
    citizens = VoucherCitizen.is_ours, VoucherCitizen.is_active
    for text, number, day in chain(
        _of_leads(db, Lead.raw_course),
        _of_files(db, SheetEnrollment, SheetEnrollment.raw_course, SheetEnrollment.is_active),
        _of_files(db, VoucherCitizen, VoucherCitizen.raw_direction, *citizens),
        _of_files(db, VoucherGroup, VoucherGroup.raw_direction),
    ):
        for part in _unknown_parts(courses, text):
            yield _Sighting(normalize_text(part), part, number, day)


def _unknown_parts(courses: DictionaryIndex, text: str) -> Sequence[str]:
    if not courses.find_all(text).unknown:
        return ()
    # Without the number, whose signs may look like those between two courses: "logoped 00/111/22/33".
    return courses.find_all(_without_phones(text)).unknown


def _is_listed(text: str) -> bool:
    """A longer text cannot be a spelling of anything."""
    return len(text) <= MAX_SPELLING


def _unknown_districts(db: Session) -> Iterator[_Sighting]:
    """A field names one district; when it names two, nobody can tell which one is meant."""
    districts = load_dictionaries(db).districts
    citizens = VoucherCitizen.is_ours, VoucherCitizen.is_active
    for text, number, day in chain(
        _of_leads(db, Lead.raw_district),
        _of_files(db, VoucherCitizen, VoucherCitizen.raw_district, *citizens),
    ):
        match = districts.find_all(text)
        if districts.find(text) is None and (match.ids or match.unknown):
            shown = _without_phones(text)
            yield _Sighting(normalize_text(shown), shown, number, day)


def _unknown_people(db: Session) -> Iterator[_Sighting]:
    """Authors of reactions and comments. A person is recognised by the Telegram id under any name; channels
    and groups are not persons, so only the name tells who has written for them."""
    operators = load_dictionaries(db).operators
    author = LeadEvent.raw_actor, LeadEvent.raw_actor_id
    query = select(*author, func.count(), func.max(LeadEvent.occurred_day)).group_by(*author)
    for name, id_, number, day in db.execute(query.where(or_(*(column.is_not(None) for column in author)))):
        person = Actor(name, id_)
        if person.find(operators) is None:
            identity = str(person.telegram_id or normalize_text(name or id_))
            yield _Sighting(identity, hide_phones(name) if name else id_, number, day, person)


_SOURCES = {
    UnrecognizedKind.COURSE: _unknown_courses,
    UnrecognizedKind.DISTRICT: _unknown_districts,
    UnrecognizedKind.OPERATOR: _unknown_people,
}


def _of_leads(db: Session, column: InstrumentedAttribute[str | None]) -> Iterable[Written]:
    query = select(column, func.count(), func.max(Lead.received_day)).where(column.is_not(None))
    return cast("Iterable[Written]", db.execute(query.group_by(column)))


def _of_files(
    db: Session,
    table: type[SheetEnrollment] | type[VoucherCitizen] | type[VoucherGroup],
    column: InstrumentedAttribute[str | None],
    *conditions: ColumnElement[bool] | InstrumentedAttribute[bool],
) -> Iterator[Written]:
    """Rows of files have no day of their own: the day they were first loaded is taken."""
    query = select(column, func.count(), func.max(table.created_at)).where(column.is_not(None), *conditions)
    for text, number, loaded_at in db.execute(query.group_by(column)):
        yield text, number, local_day(loaded_at)


# Everything between two words. An apostrophe may be the end of a word: "bog'".
_GAP = re.compile(r"(?:[\d_]|[^\w'ʻʼ‘’`´])+")


def _without_phones(text: str) -> str:
    """The text without phone numbers, so that it can be shown and used as a spelling. Digits do not matter
    in the dictionaries, hence the shorter text recognises the longer one.

    Seven digits between two words are taken for a number, whatever signs are among them. If it was a price
    or a date, nothing is lost.
    """

    def shorten(gap: re.Match[str]) -> str:
        return " " if sum(map(str.isdigit, gap[0])) >= 7 else gap[0]

    return " ".join(_GAP.sub(shorten, text).split())


def assign(
    db: Session,
    data: AssignText | AssignOperator,
    *,
    actor: User | None = None,
    request: Request | None = None,
) -> Course | District | Operator:
    """One tap on the settings page (TZ 4.4): from now on the text means the chosen entry."""
    unknown = next((text for text in unrecognized(db, data.kind) if text.key == data.key), None)
    if unknown is None:  # somebody has just assigned it
        raise ApiError(404, "not_found")
    if isinstance(data, AssignOperator):
        return _assign_person(db, unknown, data, actor, request)
    entry: Course | District
    if data.kind == UnrecognizedKind.COURSE:
        entry = _get(db, Course, data.target_id)
    else:
        entry = _get(db, District, data.target_id)
    if not entry.is_active:  # it would not be recognised
        raise ApiError(409, "not_active", name=entry.name)
    return _update(db, entry, {"aliases": [*entry.aliases, unknown.text]}, actor, request)


def _assign_person(
    db: Session, unknown: UnknownText, data: AssignOperator, actor: User | None, request: Request | None
) -> Operator:
    """The personal id is the best mark, because names change. An operator has room for one id and for one
    username, so whoever writes from a second account is recognised there by the displayed name."""
    person = unknown.person
    assert person
    username = clean_username(person.username or "")
    marks: Values = {"telegram_id": person.telegram_id} if person.telegram_id else {}
    if USERNAME.fullmatch(username):
        marks["telegram_username"] = username

    if data.target_id is None:
        # Everybody will see the name, hence the one from the list, without a phone number in it.
        name = data.display_name or " ".join(unknown.text.split())[:120]
        spelled = [person.name] if person.name and person.name != name and not marks else []
        return _create(db, Operator(display_name=name, aliases=spelled, **marks), actor, request)

    operator = _get(db, Operator, data.target_id)
    for mark, value in marks.items():
        if getattr(operator, mark) is None:
            return _update(db, operator, {mark: value}, actor, request)
    if not person.name:
        raise ApiError(409, "operator_has_account", name=operator.display_name)
    return _update(db, operator, {"aliases": [*operator.aliases, person.name]}, actor, request)
