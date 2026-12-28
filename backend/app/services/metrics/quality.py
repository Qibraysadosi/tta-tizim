"""How complete the cards of the channel are (TZ 4.7). The only indicators that include unrecognised cards."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import ColumnElement, and_, exists, func, not_, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.models import Lead, LeadPhone
from app.models.enums import ParseState
from app.services.metrics.filters import RECOGNIZED, Filters, lead_conditions, nothing_arrived, share


@dataclass(frozen=True, slots=True)
class Defect:
    count: int
    share: float | None  # of all cards


@dataclass(frozen=True, slots=True)
class DataQuality:
    """Cards of a period and how many of them have each defect; one card can have several."""

    cards: int
    no_valid_phone: Defect
    unknown_course: Defect  # something is written, but it is not in the dictionary
    no_course: Defect  # nothing is written
    unknown_district: Defect
    no_district: Defect
    without_course: Defect  # any of the two, of the cards that could be read: the list with `course_id=0`
    without_district: Defect
    unrecognized: Defect  # the parser did not understand the card at all
    duplicates: Defect  # repeated application of the same person


def _is_blank(text: InstrumentedAttribute[str | None]) -> ColumnElement[bool]:
    return func.trim(func.coalesce(text, "")) == ""


_CONDITIONS: dict[str, ColumnElement[bool]] = {
    "no_valid_phone": ~exists().where(LeadPhone.lead_id == Lead.id, LeadPhone.is_valid),
    "unknown_course": and_(Lead.course_id.is_(None), not_(_is_blank(Lead.raw_course))),
    "no_course": and_(Lead.course_id.is_(None), _is_blank(Lead.raw_course)),
    "unknown_district": and_(Lead.district_id.is_(None), not_(_is_blank(Lead.raw_district))),
    "no_district": and_(Lead.district_id.is_(None), _is_blank(Lead.raw_district)),
    "without_course": and_(Lead.course_id.is_(None), RECOGNIZED),
    "without_district": and_(Lead.district_id.is_(None), RECOGNIZED),
    "unrecognized": Lead.parse_state == ParseState.UNRECOGNIZED,
    "duplicates": Lead.duplicate_of_id.is_not(None),
}


def data_quality(db: Session, filters: Filters) -> DataQuality | None:
    """Defects of all cards of the period; None when nothing arrived in it."""
    counters = [func.count().filter(condition).label(name) for name, condition in _CONDITIONS.items()]
    query = select(func.count().label("cards"), *counters).select_from(Lead)
    row = db.execute(query.where(*lead_conditions(filters, with_unrecognized=True))).one()
    if not row.cards and nothing_arrived(db, filters):
        return None
    defects = {name: getattr(row, name) for name in _CONDITIONS}
    return DataQuality(row.cards, **{name: Defect(n, share(n, row.cards)) for name, n in defects.items()})
