"""Small builders for database rows, so that tests state only what matters to them.

Every person here is invented and every phone number is from the non-existent +998 00 range.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from itertools import count
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import TASHKENT, local_day
from app.models import (
    AdSpend,
    Attendance,
    Course,
    District,
    Lead,
    LeadEvent,
    LeadPhone,
    Match,
    Operator,
    Source,
    User,
    VoucherCitizen,
    VoucherGroup,
)
from app.models.enums import EventKind, LeadStatus, Role, SourceCode
from app.services.normalize import parse_name

_numbers = count(1)


def tashkent(day: date | str, clock: str = "10:00") -> datetime:
    """`tashkent("2026-12-22", "09:30")` -> aware UTC moment."""
    if isinstance(day, str):
        day = date.fromisoformat(day)
    hours, minutes = map(int, clock.split(":"))
    return datetime(day.year, day.month, day.day, hours, minutes, tzinfo=TASHKENT).astimezone(UTC)


def phone(number: int) -> str:
    """`phone(7)` -> "+998000000007"."""
    return f"+99800{number:07d}"


def _add(db: Session, row: Any) -> Any:
    db.add(row)
    db.flush()
    return row


def make_course(db: Session, name: str = "Massaj", **values: Any) -> Course:
    values.setdefault("code", name.lower().replace(" ", "-")[:40])  # PostgreSQL refuses longer codes
    course: Course = _add(db, Course(name=name, **values))
    return course


def make_district(db: Session, name: str = "Yunusobod", **values: Any) -> District:
    values.setdefault("code", name.lower().replace(" ", "-"))
    values.setdefault("region", "Toshkent shahri")
    district: District = _add(db, District(name=name, **values))
    return district


def make_source(db: Session, code: SourceCode = SourceCode.META_FORM) -> Source:
    """The lead source with this code, created on first use."""
    source = db.scalar(select(Source).where(Source.code == code))
    if source is None:
        source = _add(db, Source(code=code, name=str(code)))
    return source


def make_operator(db: Session, name: str = "Aziza", **values: Any) -> Operator:
    operator: Operator = _add(db, Operator(display_name=name, **values))
    return operator


def make_user(db: Session, role: Role = Role.ADMIN, **values: Any) -> User:
    number = next(_numbers)
    values.setdefault("login", f"{role}{number}")
    values.setdefault("full_name", f"Sinov {number}")
    user: User = _add(db, User(role=role, **values))
    return user


def make_lead(
    db: Session,
    name: str = "Karimova Dilnoza",
    *,
    received_at: datetime | None = None,
    phones: list[str] | None = None,
    source: SourceCode = SourceCode.META_FORM,
    **values: Any,
) -> Lead:
    """A stored lead; the first phone is the primary one."""
    received_at = received_at or tashkent("2026-12-22")
    parsed = parse_name(name)
    values.setdefault("external_id", f"tg:1:{next(_numbers)}")
    lead = Lead(
        source_id=make_source(db, source).id,
        received_at=received_at,
        received_day=local_day(received_at),
        raw_name=name,
        full_name=parsed.full_name,
        last_name=parsed.last,
        first_name=parsed.first,
        middle_name=parsed.middle,
        name_key=parsed.key,
        name_level=parsed.level,
        **values,
    )
    lead.phones = [
        LeadPhone(position=i, e164=number, raw=number, is_primary=i == 0, is_valid=True)
        for i, number in enumerate(phones or [])
    ]
    _add(db, lead)
    return lead


def make_event(
    db: Session,
    lead: Lead,
    status: LeadStatus | None = None,
    *,
    after: timedelta = timedelta(minutes=30),
    kind: EventKind | None = None,
    operator: Operator | None = None,
    **values: Any,
) -> LeadEvent:
    """A reaction when `status` is given, otherwise a comment, `after` the lead arrived."""
    occurred_at = values.pop("occurred_at", lead.received_at + after)
    values.setdefault("external_id", f"ev:{next(_numbers)}")
    event: LeadEvent = _add(
        db,
        LeadEvent(
            lead_id=lead.id,
            kind=kind or (EventKind.REACTION if status else EventKind.COMMENT),
            occurred_at=occurred_at,
            occurred_day=local_day(occurred_at),
            status_code=status,
            operator_id=operator.id if operator else None,
            **values,
        ),
    )
    return event


def make_group(db: Session, code: str = "G-1", **values: Any) -> VoucherGroup:
    group: VoucherGroup = _add(db, VoucherGroup(code=code, **values))
    return group


def make_citizen(db: Session, name: str = "Каримова Дилноза Алишер қизи", **values: Any) -> VoucherCitizen:
    """A citizen of the voucher system; belongs to our institution unless stated otherwise."""
    parsed = parse_name(name)
    values.setdefault("row_key", f"citizen-{next(_numbers)}")
    values.setdefault("is_ours", True)
    citizen: VoucherCitizen = _add(
        db,
        VoucherCitizen(
            raw_name=name,
            full_name=parsed.full_name,
            last_name=parsed.last,
            first_name=parsed.first,
            middle_name=parsed.middle,
            name_key=parsed.key,
            name_level=parsed.level,
            **values,
        ),
    )
    return citizen


def make_match(db: Session, lead: Lead, citizen: VoucherCitizen | None = None, **values: Any) -> Match:
    """The stored answer to "is this lead in the voucher system?": yes when a citizen is given."""
    values.setdefault("rules_version", "test")
    values.setdefault("computed_at", tashkent("2026-12-22"))
    citizen_id = citizen.id if citizen else None
    match: Match = _add(
        db, Match(lead_id=lead.id, citizen_id=citizen_id, is_found=citizen is not None, **values)
    )
    return match


def make_attendance(
    db: Session, citizen: VoucherCitizen, day: date, hours: str = "4", group: VoucherGroup | None = None
) -> Attendance:
    """Hours of one day, in the present group of the citizen unless another one is given."""
    group_id = group.id if group else citizen.group_id
    attendance: Attendance = _add(
        db, Attendance(citizen_id=citizen.id, group_id=group_id, day=day, hours=Decimal(hours))
    )
    return attendance


def make_ad(db: Session, day: date, spend: str, **values: Any) -> AdSpend:
    """One row of an advertising report that has no other columns unless they are given."""
    values.setdefault("row_key", f"ad-{next(_numbers)}")
    values.setdefault("campaign", "Lid")
    values.setdefault("currency", "USD")
    ad: AdSpend = _add(db, AdSpend(day=day, spend=Decimal(spend), **values))
    return ad
