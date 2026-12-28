"""Lists of the pages: leads, one lead with its history, the matching table, days of operators (TZ 4.8).

What counts as processed, neglected or "in the voucher system" is decided in services/metrics; here those
conditions are only combined with the search of a page. A request takes a fixed number of queries, however
many rows it shows.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, Select, String, cast, exists, false, func, not_, or_, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from app.api.errors import ApiError
from app.models import (
    Course,
    District,
    KpiDaily,
    Lead,
    LeadEvent,
    LeadPhone,
    Match,
    Operator,
    SheetEnrollment,
    Source,
    VoucherCitizen,
)
from app.models.enums import KpiDimension, LeadStatus, MatchRule, ParseState
from app.schemas.common import Page, PageQuery
from app.schemas.indicators import Named, NamedDistrict
from app.schemas.leads import (
    LeadDetail,
    LeadEventOut,
    LeadLine,
    LeadPage,
    LeadPhoneOut,
    LeadRow,
    LeadSearch,
    OtherApplication,
    PeriodOf,
)
from app.schemas.matching import (
    Citizen,
    CitizenGroup,
    MatchAnswer,
    MatchCounts,
    MatchOut,
    MatchPage,
    MatchRow,
    MatchRules,
    MatchSearch,
    MatchSubject,
    SheetPlace,
)
from app.schemas.operators import OperatorDay, OperatorDays
from app.services.app_settings import AppSettings, MatchingSettings
from app.services.metrics.coverage import IN_VOUCHER, SEVERAL, TO_CHECK, has_voucher_data, with_voucher
from app.services.metrics.filters import (
    COUNTED_EVENT,
    RECOGNIZED,
    UNKNOWN,
    Filters,
    event_conditions,
    lead_conditions,
)
from app.services.metrics.leads import Waiting, data_reach
from app.services.metrics.operators import work_pairs
from app.services.normalize import fold_word, mask_phone, normalize_phone, to_latin
from app.services.worktime import work_seconds

EXCERPT = 120  # characters of a card without a name

# The conditions of the metrics as plain yes or no: without a match they are NULL.
FOUND: ColumnElement[bool] = func.coalesce(IN_VOUCHER, false())
CHECK: ColumnElement[bool] = func.coalesce(TO_CHECK, false())


# ------------------------------------------------------------------------------------ names and phone numbers
@dataclass(frozen=True, slots=True)
class View:
    """What all rows of one answer have in common.

    The names are keyed by id. None never occurs as a key, so what was not recognised has no name.
    """

    courses: dict[int | None, Named]
    districts: dict[int | None, NamedDistrict]
    sources: dict[int | None, Named]
    operators: dict[int | None, Named]
    has_vouchers: bool  # False: nobody can tell yet who is in the voucher system
    full_phones: bool  # False: phone numbers are masked, also inside texts (TZ 4.11)

    @classmethod
    def load(cls, db: Session, *, full_phones: bool) -> View:
        return cls(
            courses=course_names(db),
            districts=district_names(db),
            sources=source_names(db),
            operators=operator_names(db),
            has_vouchers=has_voucher_data(db),
            full_phones=full_phones,
        )

    def phone(self, e164: str | None, raw: str = "") -> str:
        """A valid number, otherwise what was written in its place."""
        if e164 is None:
            return self.text(raw)
        return e164 if self.full_phones else mask_phone(e164)

    def text(self, text: str) -> str:
        return text if self.full_phones else hide_phones(text)


def course_names(db: Session) -> dict[int | None, Named]:
    return {row.id: Named.model_validate(row) for row in db.execute(select(Course.id, Course.name))}


def district_names(db: Session) -> dict[int | None, NamedDistrict]:
    query = select(District.id, District.name, District.region)
    return {row.id: NamedDistrict.model_validate(row) for row in db.execute(query)}


def source_names(db: Session) -> dict[int | None, Named]:
    return {row.id: Named.model_validate(row) for row in db.execute(select(Source.id, Source.name))}


def operator_names(db: Session) -> dict[int | None, Named]:
    query = select(Operator.id, Operator.display_name.label("name"))
    return {row.id: Named.model_validate(row) for row in db.execute(query)}


# The letter O typed for a zero: "9O 123", "OO 111"; but not in "Olim", "o'zi" or "Umido".
_LETTER_O = re.compile(
    r"(?<=\d)[oOоО]+(?![^\W\d_]|['ʻʼ‘’`´])|(?<![^\W\d_])(?:[oOоО]+(?=\d)|[oOоО]{2,}(?![^\W\d_]))"
)
_DATE = r"(?<!\d)(?:0?[1-9]|[12]\d|3[01])[./-](?:0?[1-9]|1[0-2])[./-](?:19|20)\d\d(?!\d)"
# What people and phones put between digits: punctuation, dashes, invisible marks, parts of emoji digits. But
# not a comma or a colon, which separate other things: "10:30, 25.12".
_BETWEEN = (
    r"[\s().+/\\_*\u00ad\u200b-\u200f\u2010-\u2015\u202a-\u202e\u2060-\u2069\u20e3\u2212\ufe00-\ufe0f\ufeff-]"
)
_WITH_COMMAS = r"(?<!\d)(?:998, ?)?\d\d, ?\d{3}, ?\d\d, ?\d\d(?!\d)"  # "00,111,22,33": the groups of a phone
# Seven digits are a number without the code of the operator.
_NUMBER = re.compile(rf"(?P<date>{_DATE})|{_WITH_COMMAS}|\d(?:{_BETWEEN}{{0,4}}\d){{6,}}")


def hide_phones(text: str) -> str:
    """Masks every phone number inside a text: "+998 90 *** ** 67". Dates stay readable.

    Long numbers that are no phones are masked too: hiding a price is better than showing a phone.
    """
    readable = _LETTER_O.sub(lambda match: "0" * len(match[0]), text)
    shown = list(text)
    for number in _NUMBER.finditer(readable):
        if number["date"]:
            continue
        digits = [i for i in range(*number.span()) if readable[i].isdecimal()]
        has_country = len(digits) >= 12 and "".join(readable[i] for i in digits[:3]) == "998"
        for i in digits[5 if has_country else 2 : -2]:
            shown[i] = "*"
    return "".join(shown)


# ----------------------------------------------------------------------------------------------------- search
def _text_conditions(
    text: str, person: type[Lead] | type[SheetEnrollment], *, full_phones: bool
) -> list[ColumnElement[bool]]:
    """Every word is a part of the name and the digits are a part of a phone number.

    A name is compared as it is shown and in its folded form, which forgives the alphabet and the usual
    differences in spelling. Whoever may not see phone numbers has to know the whole number: otherwise the
    hidden digits could be found out one by one.
    """
    if not text:
        return []
    # Read in Latin first: a lonely "ь" has no Latin form, and an empty word would be a part of every name.
    words = [word for word in to_latin(text).split() if any(char.isalpha() for char in word)]
    digits = re.sub(r"[^0-9]", "", text)
    conditions = [_name_has(word, person) for word in words]
    if digits:
        conditions.append(
            _phone_has(digits, person) if full_phones else _phone_is(normalize_phone(digits), person)
        )
    return conditions or [false()]  # only punctuation: nobody is called like that


def _name_has(word: str, person: type[Lead] | type[SheetEnrollment]) -> ColumnElement[bool]:
    shown = func.lower(person.full_name).contains(word.lower(), autoescape=True)
    folded = fold_word(word)
    return or_(shown, person.name_key.contains(folded)) if folded else shown


def _phone_has(digits: str, person: type[Lead] | type[SheetEnrollment]) -> ColumnElement[bool]:
    if person is Lead:
        return exists().where(LeadPhone.lead_id == Lead.id, LeadPhone.e164.contains(digits))
    return cast(SheetEnrollment.phones, String).contains(digits)


def _phone_is(e164: str | None, person: type[Lead] | type[SheetEnrollment]) -> ColumnElement[bool]:
    return _phone_has(e164, person) if e164 else false()


# ------------------------------------------------------------------------------------------------------ leads
def find_leads(
    db: Session,
    filters: Filters,
    search: LeadSearch,
    settings: AppSettings,
    paging: PageQuery,
    *,
    full_phones: bool,
) -> LeadPage:
    """One page of the leads that fit the filters and the search, newest first."""
    view, waiting = View.load(db, full_phones=full_phones), Waiting.of(data_reach(db), settings)
    conditions, unknown = _search_conditions(filters, search, view, waiting), 0
    if search.neglected and waiting:
        others = search.model_copy(update={"neglected": None})
        unknown = _count_leads(
            db, [*_search_conditions(filters, others, view, waiting), waiting.is_unknown()]
        )
    return LeadPage(
        items=[
            _lead_row(lead, is_found, to_check, view, waiting, settings)
            for lead, is_found, to_check in db.execute(_lead_list(conditions, paging))
        ],
        total=_count_leads(db, conditions),
        page=paging.page,
        page_size=paging.page_size,
        as_of=waiting.as_of if waiting else None,
        unknown=unknown,
    )


def find_lead_lines(
    db: Session,
    filters: Filters,
    search: LeadSearch,
    settings: AppSettings,
    paging: PageQuery,
    *,
    full_phones: bool,
) -> Page[LeadLine]:
    """The same list for a file: the same leads in the same order, with more about each of them."""
    view, waiting = View.load(db, full_phones=full_phones), Waiting.of(data_reach(db), settings)
    conditions = _search_conditions(filters, search, view, waiting)
    return Page[LeadLine](
        items=[
            LeadLine(
                **dict(_lead_row(lead, is_found, to_check, view, waiting, settings)),
                phones=[
                    view.phone(phone.e164, phone.raw)
                    for phone in sorted(lead.phones, key=lambda phone: not phone.is_primary)
                ],
                courses=_courses([lead.course_id, *lead.extra_course_ids], view),
                first_response_at=lead.first_response_at,
            )
            for lead, is_found, to_check in db.execute(_lead_list(conditions, paging))
        ],
        total=_count_leads(db, conditions),
        page=paging.page,
        page_size=paging.page_size,
    )


def _lead_list(conditions: list[ColumnElement[bool]], paging: PageQuery) -> Select[tuple[Lead, bool, bool]]:
    return (
        with_voucher(select(Lead, FOUND, CHECK).select_from(Lead))
        .where(*conditions)
        .options(selectinload(Lead.phones))
        .order_by(Lead.received_at.desc(), Lead.id.desc())
        .offset(paging.offset)
        .limit(paging.page_size)
    )


def _count_leads(db: Session, conditions: list[ColumnElement[bool]]) -> int:
    return db.scalar(with_voucher(select(func.count()).select_from(Lead)).where(*conditions)) or 0


def _search_conditions(
    filters: Filters, search: LeadSearch, view: View, waiting: Waiting | None
) -> list[ColumnElement[bool]]:
    conditions = lead_conditions(filters, with_unrecognized=search.unrecognized)
    if search.by == PeriodOf.WORK:
        conditions = [Lead.id.in_(select(LeadEvent.lead_id).where(*event_conditions(filters)))]
    if search.unrecognized:
        conditions.append(not_(RECOGNIZED))
    if search.status:
        codes = [status for status in search.status if status != "none"]
        without = Lead.current_status.is_(None) if "none" in search.status else false()
        conditions.append(or_(Lead.current_status.in_(codes), without))
    if search.neglected is not None:
        is_neglected = waiting.is_neglected() if waiting else false()
        conditions.append(is_neglected if search.neglected else not_(is_neglected))
    if search.duplicates is not None:
        is_first = Lead.duplicate_of_id.is_(None)
        conditions.append(not_(is_first) if search.duplicates else is_first)
    if search.in_voucher is not None:
        is_known = FOUND if search.in_voucher else not_(FOUND)
        conditions.append(is_known if view.has_vouchers else false())
    return conditions + _text_conditions(search.q, Lead, full_phones=view.full_phones)


def _lead_row(
    lead: Lead,
    is_found: bool,
    to_check: bool,
    view: View,
    waiting: Waiting | None,
    settings: AppSettings,
) -> LeadRow:
    # Who came after the last answers that are loaded may have been answered long ago.
    is_known = waiting is not None and lead.received_at <= waiting.as_of
    untouched = waiting if is_known and _is_lead(lead) and not lead.events_count else None
    phone = next((phone for phone in lead.phones if phone.is_primary), next(iter(lead.phones), None))
    return LeadRow(
        id=lead.id,
        received_at=lead.received_at,
        full_name=lead.full_name or None,
        excerpt=None if lead.full_name else " ".join(view.text(lead.raw_text).split())[:EXCERPT] or None,
        phone=view.phone(phone.e164, phone.raw) if phone else None,
        age=lead.age,
        is_eligible=None if lead.age is None else lead.age >= settings.leads.min_age,
        course=view.courses.get(lead.course_id),
        raw_course=lead.raw_course and view.text(lead.raw_course),
        district=view.districts.get(lead.district_id),
        raw_district=lead.raw_district and view.text(lead.raw_district),
        source=view.sources[lead.source_id],
        status=lead.current_status,
        operator=view.operators.get(lead.status_operator_id) or view.operators.get(lead.responder_id),
        comments=lead.comments_count,
        is_processed=lead.events_count > 0,
        is_neglected=untouched is not None and lead.received_at <= untouched.neglected_until,
        waiting_sec=work_seconds(lead.received_at, untouched.as_of, settings.work) if untouched else None,
        is_duplicate=lead.duplicate_of_id is not None,
        in_voucher=is_found if _is_lead(lead) and view.has_vouchers else None,
        to_check=to_check,
    )


def lead_detail(
    db: Session, lead_id: int, settings: AppSettings, *, operator_id: int | None, full_phones: bool
) -> LeadDetail:
    """One lead with its history. An operator can only open what his own list may show."""
    query = with_voucher(select(Lead, FOUND, CHECK, Match).select_from(Lead)).where(
        Lead.id == lead_id, *_open_to(operator_id)
    )
    row = db.execute(
        query.options(
            selectinload(Lead.phones),
            selectinload(Lead.events).joinedload(LeadEvent.operator),
            contains_eager(Match.citizen).joinedload(VoucherCitizen.group),
        )
    ).one_or_none()
    if row is None:
        raise ApiError(404, "not_found")
    lead, is_found, to_check, match = row._tuple()
    view = View.load(db, full_phones=full_phones)
    waiting = Waiting.of(data_reach(db), settings)
    return LeadDetail(
        lead=_lead_row(lead, is_found, to_check, view, waiting, settings),
        raw_text=view.text(lead.raw_text),
        parse_state=lead.parse_state,
        phones=[
            LeadPhoneOut(
                number=view.phone(phone.e164, phone.raw), is_primary=phone.is_primary, is_valid=phone.is_valid
            )
            for phone in lead.phones
        ],
        extra_courses=_courses(lead.extra_course_ids, view),
        status_at=lead.current_status_at,
        responder=view.operators.get(lead.responder_id),
        first_response_at=lead.first_response_at,
        first_response_sec=lead.first_response_sec,
        first_response_work_sec=lead.first_response_work_sec,
        events=[_event(event, view) for event in lead.events],
        is_work_known=waiting is not None and lead.received_at <= waiting.as_of,
        other_applications=_other_applications(db, lead, operator_id, view),
        match=_match(match, is_found, to_check, view) if _is_lead(lead) else None,
        rules=MatchRules.model_validate(settings.matching),
    )


def _is_lead(card: Lead) -> bool:
    """Other cards may be adverts: nobody waits for an answer or is looked for in the voucher list."""
    return card.parse_state != ParseState.UNRECOGNIZED


def _open_to(operator_id: int | None) -> list[ColumnElement[bool]]:
    if operator_id is None:
        return []
    own = select(LeadEvent.lead_id).where(LeadEvent.operator_id == operator_id, COUNTED_EVENT)
    return [Lead.id.in_(own)]


def _event(event: LeadEvent, view: View) -> LeadEventOut:
    return LeadEventOut(
        id=event.id,
        kind=event.kind,
        at=event.occurred_at,
        is_time_estimated=event.time_estimated,
        status=event.status_code,
        emoji=event.emoji,
        text=event.text and view.text(event.text),
        operator=view.operators.get(event.operator_id),
        is_operator_inferred=event.operator_inferred,
        author=None if event.operator else event.raw_actor and view.text(event.raw_actor),
        removed_at=event.removed_at,
        is_counted=event.operator is None or event.operator.counts_in_reports,
    )


def _other_applications(
    db: Session, lead: Lead, operator_id: int | None, view: View
) -> list[OtherApplication]:
    first = lead.duplicate_of_id or lead.id
    same_person = or_(Lead.id == first, Lead.duplicate_of_id == first)
    query = select(Lead.id, Lead.received_at, Lead.course_id, Lead.raw_course, Lead.current_status).where(
        same_person, Lead.id != lead.id, *_open_to(operator_id)
    )
    return [
        OtherApplication(
            id=row.id,
            received_at=row.received_at,
            course=view.courses.get(row.course_id),
            raw_course=row.raw_course and view.text(row.raw_course),
            status=row.current_status,
        )
        for row in db.execute(query.order_by(Lead.received_at, Lead.id))
    ]


def _courses(ids: Sequence[int | None], view: View) -> list[Named]:
    return [course for i in ids if (course := view.courses.get(i))]


# --------------------------------------------------------------------------------------------- matching table
def find_matches(
    db: Session,
    filters: Filters,
    search: MatchSearch,
    settings: MatchingSettings,
    paging: PageQuery,
    *,
    full_phones: bool,
) -> MatchPage:
    """One page of the table "is this person in the voucher system?", with the numbers of every answer.

    Leads come newest first, rows of the sheet as they stand in the file. The sheet knows neither dates nor
    districts, sources or operators: only the course filter applies to it.
    """
    view = View.load(db, full_phones=full_phones)
    everybody = _match_scope(filters, search, view)
    chosen = [*everybody, *_answer_conditions(search, view)]
    if search.subject == MatchSubject.LEADS:
        query = _with_match(select(Lead, FOUND, CHECK, Match), search.subject).options(
            selectinload(Lead.phones)
        )
        query = query.order_by(Lead.received_at.desc(), Lead.id.desc())
    else:
        sheet = SheetEnrollment
        query = _with_match(select(sheet, FOUND, CHECK, Match), search.subject)
        query = query.order_by(sheet.sheet_name, sheet.row_number, sheet.id)
    query = query.options(contains_eager(Match.citizen).joinedload(VoucherCitizen.group))
    rows = db.execute(query.where(*chosen).offset(paging.offset).limit(paging.page_size))
    return MatchPage(
        items=[
            _match_row(person, is_found, to_check, match, view) for person, is_found, to_check, match in rows
        ],
        total=db.scalar(_with_match(select(func.count()), search.subject).where(*chosen)) or 0,
        page=paging.page,
        page_size=paging.page_size,
        counts=_match_counts(db, search.subject, everybody, view),
        rules=MatchRules.model_validate(settings),
    )


def _with_match(query: Select[Any], subject: MatchSubject) -> Select[Any]:
    """Every person of the table with the stored answer and the citizen found."""
    if subject == MatchSubject.LEADS:
        return with_voucher(query.select_from(Lead))
    return (
        query.select_from(SheetEnrollment)
        .outerjoin(Match, Match.sheet_enrollment_id == SheetEnrollment.id)
        .outerjoin(VoucherCitizen, VoucherCitizen.id == Match.citizen_id)
    )


def _match_scope(filters: Filters, search: MatchSearch, view: View) -> list[ColumnElement[bool]]:
    courses = filters.course_ids
    if search.subject == MatchSubject.LEADS:
        return [*lead_conditions(filters), *_text_conditions(search.q, Lead, full_phones=view.full_phones)]
    return [
        SheetEnrollment.is_active.is_(True),
        *([func.coalesce(SheetEnrollment.course_id, UNKNOWN).in_(courses)] if courses else []),
        *_text_conditions(search.q, SheetEnrollment, full_phones=view.full_phones),
    ]


def _answer_conditions(search: MatchSearch, view: View) -> list[ColumnElement[bool]]:
    if search.result is None and not search.rule:
        return []
    if not view.has_vouchers:
        return [false()]
    answers = {MatchAnswer.FOUND: FOUND, MatchAnswer.NOT_FOUND: not_(FOUND), MatchAnswer.CHECK: CHECK}
    conditions = [answers[search.result]] if search.result else []
    if search.rule:
        conditions += [FOUND, Match.rule.in_(search.rule)]
    return conditions


def _match_counts(
    db: Session, subject: MatchSubject, everybody: list[ColumnElement[bool]], view: View
) -> MatchCounts:
    counters = [
        func.count().label("total"),
        func.count().filter(FOUND).label("found"),
        func.count().filter(CHECK).label("to_check"),
        func.count().filter(SEVERAL).label("several"),
        *(func.count().filter(FOUND, Match.rule == rule).label(rule.name) for rule in MatchRule),
    ]
    row = db.execute(_with_match(select(*counters), subject).where(*everybody)).one()
    if not view.has_vouchers:
        return MatchCounts(
            total=row.total, found=None, not_found=None, to_check=None, several=None, rules=None
        )
    return MatchCounts(
        total=row.total,
        found=row.found,
        not_found=row.total - row.found,
        to_check=row.to_check,
        several=row.several,
        rules={rule: getattr(row, rule.name) for rule in MatchRule},
    )


def _match_row(
    person: Lead | SheetEnrollment, is_found: bool, to_check: bool, match: Match | None, view: View
) -> MatchRow:
    received_at, place = None, None
    if isinstance(person, Lead):
        received_at = person.received_at
        phones = [view.phone(phone.e164, phone.raw) for phone in person.phones]
    else:
        note = person.voucher_note and view.text(person.voucher_note)
        place = SheetPlace(sheet_name=person.sheet_name, row_number=person.row_number, note=note)
        phones = [view.phone(number) for number in person.phones]
        if not phones and person.raw_phone:
            phones = [view.text(person.raw_phone)]
    return MatchRow(
        id=person.id,
        received_at=received_at,
        place=place,
        full_name=person.full_name or None,
        raw_name=view.text(person.raw_name),
        phones=phones,
        courses=_courses([person.course_id, *person.extra_course_ids], view),
        raw_course=person.raw_course and view.text(person.raw_course),
        match=_match(match, is_found, to_check, view),
    )


def _match(match: Match | None, is_found: bool, to_check: bool, view: View) -> MatchOut | None:
    """The stored answer. It is kept as codes and numbers, see `matching.engine.MatchResult`."""
    if not view.has_vouchers:
        return None
    detail = match.detail if match else {}
    citizen = match.citizen if match and is_found else None
    return MatchOut(
        is_found=is_found,
        to_check=to_check,
        rule=match.rule if match and is_found else None,
        flags=match.flags if match else [],
        similarity=detail.get("similarity"),
        others=detail.get("others"),
        has_same_phone=detail.get("phone"),
        reason=detail.get("reason"),
        citizen=_citizen(citizen, view) if citizen else None,
    )


def _citizen(citizen: VoucherCitizen, view: View) -> Citizen:
    group = citizen.group
    return Citizen(
        full_name=citizen.full_name,
        raw_name=view.text(citizen.raw_name),
        phones=[view.phone(number) for number in citizen.phones],
        district=view.districts.get(citizen.district_id),
        raw_district=citizen.raw_district and view.text(citizen.raw_district),
        institution=citizen.institution and view.text(citizen.institution),
        course=view.courses.get(citizen.course_id),
        raw_direction=citizen.raw_direction and view.text(citizen.raw_direction),
        status=citizen.status_code,
        raw_status=citizen.raw_status and view.text(citizen.raw_status),
        added_on=citizen.added_on,
        voucher_on=citizen.voucher_on,
        group=CitizenGroup(id=group.id, code=group.code) if group else None,
    )


# ------------------------------------------------------------------------------------------ days of operators
def operator_series(db: Session, filters: Filters, settings: AppSettings) -> list[OperatorDays]:
    """The days of every operator apart, by name, so that a chart gives them the same colours in every period.

    Without filters on the leads the numbers are ready in `kpi_daily`.
    """
    if filters.course_ids or filters.district_ids or filters.source_ids:
        keys = {"operator_id": LeadEvent.operator_id, "day": LeadEvent.occurred_day}
        work = work_pairs(event_conditions(filters), settings, **keys).c
        keladi = func.count().filter(work.status == LeadStatus.KELADI)
        operator = func.coalesce(work.operator_id, UNKNOWN)
        query = select(operator, work.day, func.count(), keladi).group_by(operator, work.day)
    else:
        query = select(KpiDaily.key, KpiDaily.day, KpiDaily.leads, KpiDaily.keladi).where(
            KpiDaily.dimension == KpiDimension.OPERATOR, KpiDaily.day.between(filters.first, filters.last)
        )
        if filters.operator_ids:
            query = query.where(KpiDaily.key.in_(filters.operator_ids))
    found: defaultdict[int, dict[date, OperatorDay]] = defaultdict(dict)
    for operator_id, day, handled, came in db.execute(query):
        found[operator_id][day] = OperatorDay(day=day, handled=handled, keladi=came)
    names = operator_names(db)
    by_name = sorted(found, key=lambda i: (i == UNKNOWN, names[i].name if i in names else "", i))
    return [
        OperatorDays(
            operator=names.get(operator_id),
            days=[
                found[operator_id].get(day) or OperatorDay(day=day, handled=0, keladi=0)
                for day in filters.each_day()
            ],
        )
        for operator_id in by_name
    ]
