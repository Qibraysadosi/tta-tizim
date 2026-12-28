"""Puts the home page together: tiles, the chart, the list of what needs attention (TZ 4.8, page 2).

Every number comes from services/metrics. What is decided here is only which periods are compared and what
is worth an alert.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import cache

from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.core.clock import local_day, local_today, utc_now
from app.models import ImportBatch
from app.models.enums import ImportStatus
from app.schemas.ads import Gap
from app.schemas.indicators import Period, StatusCounts
from app.schemas.operators import Work, WorkDay
from app.schemas.overview import (
    Alert,
    AlertCode,
    AlertTarget,
    CostTile,
    CountTile,
    CoverageTile,
    LeadCost,
    LeadsTile,
    NeglectedTile,
    OperatorWork,
    Overview,
    OverviewDay,
    OverviewTiles,
    Severity,
    ShareTile,
)
from app.services.app_settings import AppSettings
from app.services.backups import last_backup
from app.services.dictionary_admin import leads_with_unknown_course
from app.services.importers.freshness import source_freshness
from app.services.metrics import operators
from app.services.metrics.ads import AdSummary, ad_summary
from app.services.metrics.coverage import Coverage, voucher_coverage
from app.services.metrics.daily import daily_series
from app.services.metrics.exam import ExamLists, ExamMark, Student, exam_lists
from app.services.metrics.filters import Filters, change
from app.services.metrics.leads import LeadCounts, Neglected, Reach, data_reach, lead_counts, neglected_leads
from app.services.metrics.quality import data_quality

SERIES_DAYS = 30
DAY = timedelta(days=1)
MAX_DEFECT_SHARE = 0.05  # when more cards than this were not understood, somebody should have a look
FAILED_IMPORT_AGE = timedelta(days=7)  # an older failure is no news any more
MAX_BACKUP_AGE = timedelta(days=2)  # one is made every night
BACKUP_SETUP_TIME = timedelta(days=7)  # after the first import

# How urgent an alert is and which page helps.
_KINDS: dict[AlertCode, tuple[Severity, AlertTarget | None]] = {
    AlertCode.STUDENTS_NOT_ADMITTED: (Severity.CRITICAL, AlertTarget.GROUPS),
    AlertCode.STUDENTS_CANNOT_REACH: (Severity.CRITICAL, AlertTarget.GROUPS),
    AlertCode.WORK_MISSING: (Severity.WARNING, AlertTarget.IMPORT),
    AlertCode.NEGLECTED_LEADS: (Severity.WARNING, AlertTarget.LEADS),
    AlertCode.WORK_OUTDATED: (Severity.WARNING, AlertTarget.IMPORT),
    AlertCode.STUDENTS_BEHIND_PACE: (Severity.WARNING, AlertTarget.GROUPS),
    AlertCode.IMPORT_FAILED: (Severity.WARNING, AlertTarget.IMPORT),
    AlertCode.IMPORT_STALE: (Severity.WARNING, AlertTarget.IMPORT),
    AlertCode.BACKUP_STALE: (Severity.WARNING, None),
    AlertCode.BACKUP_MISSING: (Severity.WARNING, None),
    AlertCode.UNRECOGNIZED_CARDS: (Severity.WARNING, AlertTarget.LEADS),
    AlertCode.UNKNOWN_COURSES: (Severity.WARNING, AlertTarget.SETTINGS),
    AlertCode.IMPORT_MISSING: (Severity.INFO, AlertTarget.IMPORT),
}


def build_overview(db: Session, filters: Filters, settings: AppSettings, *, sees_all: bool) -> Overview:
    """The home page for the given filters. Operators (`sees_all` is false) get no students, money or alerts.

    A lead that nobody has touched belongs to no operator. So with an operator filter the share of processed
    leads would always be 100 % and the neglected ones 0; they are left out, and the work itself is shown.
    """
    # Tiles, costs and alerts ask for the same numbers: the database counts each of them once.
    count_leads, count_vouchers = cache(lead_counts), cache(voucher_coverage)
    reach, today = data_reach(db), local_today()
    as_of = reach.as_of if reach else None
    of_operators = bool(filters.operator_ids)

    @cache
    def count_neglected(days: Filters) -> Neglected | None:
        return None if of_operators else neglected_leads(db, days, settings, reach=reach, limit=0)

    previous = filters.previous(as_of)
    counts, counts_before = count_leads(db, filters), count_leads(db, previous)
    this_day = _days(filters, today, today)
    week = _days(filters, today - today.weekday() * DAY, today)
    month = _days(filters, today - (SERIES_DAYS - 1) * DAY, today)
    yesterday = this_day.shifted(-1, as_of)
    # What tells about answers goes as far as they are loaded, and so does the period beside it.
    known, known_week = (reach.answered(days) if reach else None for days in (filters, week))
    before = filters.previous(known.until or as_of) if known else previous
    last_week = week.shifted(-7, known_week.until or as_of if known_week else as_of)
    exam = exam_lists(db, settings, filters.course_ids, recent_only=True) if sees_all else None
    return Overview(
        period=Period.of(filters),
        previous_period=Period.of(previous),
        as_of=as_of,
        tiles=OverviewTiles(
            today_leads=_count_tile(
                _leads(count_leads(db, this_day)), _leads(count_leads(db, yesterday)), yesterday
            ),
            week_keladi=_count_tile(
                _keladi(count_leads(db, known_week)) if known_week else None,
                _keladi(count_leads(db, last_week)),
                last_week,
            ),
            leads=LeadsTile(
                **dict(_count_tile(_leads(counts), _leads(counts_before), previous)),
                persons=counts.persons if counts else None,
            ),
            processed_share=_share_tile(
                _processed(count_leads(db, known)) if known and not of_operators else None,
                None if of_operators else _processed(count_leads(db, before)),
                before,
            ),
            neglected=_neglected_tile(count_neglected(filters), reach, settings),
            voucher_coverage=_coverage_tile(
                count_vouchers(db, filters), count_vouchers(db, previous), previous
            ),
            not_admitted=len(exam.not_admitted) if exam else None,
            # The price of a voucher is not on this page, so nobody has to be looked up for it.
            cost_per_lead=_cost_tile(
                ad_summary(db, filters, as_of=as_of, count_leads=count_leads, count_vouchers=None),
                ad_summary(db, previous, as_of=as_of, count_leads=count_leads, count_vouchers=None),
            )
            if sees_all
            else None,
        ),
        statuses=StatusCounts.model_validate(counts.statuses) if counts and counts.statuses else None,
        work=_work(db, filters, this_day, week, month, settings, as_of) if of_operators else None,
        series=[
            OverviewDay(
                day=point.day,
                leads=point.leads,
                processed=point.processed,
                keladi=point.statuses.keladi if point.statuses else None,
                in_voucher=point.in_voucher,
            )
            for point in daily_series(db, month, reach=reach)
        ],
        alerts=_alerts(db, month, settings, count_neglected(month), exam, reach) if sees_all else [],
    )


def _days(filters: Filters, first: date, last: date) -> Filters:
    return replace(filters, first=first, last=last)


# ------------------------------------------------------------------------------------------------------ tiles
def _leads(counts: LeadCounts | None) -> int | None:
    return counts.leads if counts else None


def _keladi(counts: LeadCounts | None) -> int | None:
    return counts.statuses.keladi if counts and counts.statuses else None


def _processed(counts: LeadCounts | None) -> float | None:
    return counts.processed_share if counts else None


def _count_tile(value: int | None, previous: int | None, compared_with: Filters) -> CountTile:
    return CountTile(
        value=value,
        previous=previous,
        previous_until=compared_with.until,
        change=change(value, previous),
    )


def _share_tile(value: float | None, previous: float | None, compared_with: Filters) -> ShareTile:
    points = None if value is None or previous is None else value - previous
    return ShareTile(value=value, previous=previous, previous_until=compared_with.until, change=points)


def _neglected_tile(found: Neglected | None, reach: Reach | None, settings: AppSettings) -> NeglectedTile:
    return NeglectedTile(
        count=found.count if found else None,
        hours=settings.leads.neglect_hours,
        as_of=reach.work_until if reach else None,
        unknown=found.unknown if found else 0,
    )


def _coverage_tile(
    coverage: Coverage | None, before: Coverage | None, compared_with: Filters
) -> CoverageTile:
    share = coverage.found_share if coverage else None
    share_before = before.found_share if before else None
    return CoverageTile(
        **dict(_share_tile(share, share_before, compared_with)),
        leads=coverage.leads if coverage else None,
        found=coverage.found if coverage else None,
        to_check=coverage.to_check if coverage else None,
        several=coverage.several if coverage else None,
    )


def _cost_tile(summary: AdSummary, previous: AdSummary) -> CostTile:
    before = {costs.currency: costs.per_lead for costs in previous.costs}

    def number(amount: Decimal | None) -> float | None:
        return None if amount is None else float(amount)

    return CostTile(
        costs=[
            LeadCost(
                currency=costs.currency,
                spend=costs.spend,
                value=costs.per_lead,
                previous=before.get(costs.currency),
                change=change(number(costs.per_lead), number(before.get(costs.currency))),
                per_keladi=costs.per_keladi,
            )
            for costs in summary.costs
        ],
        reason=summary.reason,
        first_day=summary.first_day,
        last_day=summary.last_day,
        gaps=[Gap.model_validate(gap) for gap in summary.gaps],
    )


# ------------------------------------------------------------------------------------------ work of operators
def _work(
    db: Session,
    filters: Filters,
    this_day: Filters,
    week: Filters,
    month: Filters,
    settings: AppSettings,
    as_of: datetime | None,
) -> OperatorWork:
    def total(days: Filters) -> operators.Work | None:
        return operators.operator_table(db, days, settings).total

    def handled(work: operators.Work | None) -> int | None:
        return work.handled if work else None

    def keladi(work: operators.Work | None) -> int | None:
        return work.statuses.keladi if work else None

    period, previous = total(filters), filters.previous(as_of)
    yesterday, last_week = this_day.shifted(-1, as_of), week.shifted(-7, as_of)
    return OperatorWork(
        today=_count_tile(handled(total(this_day)), handled(total(yesterday)), yesterday),
        week_keladi=_count_tile(keladi(total(week)), keladi(total(last_week)), last_week),
        handled=_count_tile(handled(period), handled(total(previous)), previous),
        period=Work.model_validate(period) if period else None,
        series=[WorkDay.model_validate(day) for day in operators.operator_days(db, month, settings)],
    )


# ----------------------------------------------------------------------------------------------------- alerts
def _alerts(
    db: Session,
    month: Filters,
    settings: AppSettings,
    neglected: Neglected | None,
    exam: ExamLists | None,
    reach: Reach | None,
) -> list[Alert]:
    """What needs attention, the most urgent first.

    Leads and cards are those of the last 30 days, whatever period the page shows: with "today" chosen, the
    people who have been waiting since yesterday must not disappear.
    """
    found = [
        *_student_alerts(exam),
        *_import_alerts(db, settings),
        *_backup_alerts(db),
        *_card_alerts(db, month),
    ]
    if reach and reach.work_until is None:
        found.append(_alert(AlertCode.WORK_MISSING))
    if neglected and neglected.count:
        found.append(_alert(AlertCode.NEGLECTED_LEADS, neglected.count, hours=settings.leads.neglect_hours))
    if neglected and neglected.unknown:
        until = neglected.as_of.isoformat()
        found.append(_alert(AlertCode.WORK_OUTDATED, neglected.unknown, as_of=until))
    severities, codes = list(Severity), list(AlertCode)
    return sorted(found, key=lambda alert: (severities.index(alert.severity), codes.index(alert.code)))


def _alert(code: AlertCode, count: int | None = None, **params: str | int | float) -> Alert:
    severity, target = _KINDS[code]
    return Alert(code=code, severity=severity, count=count, params=params, target=target)


def _student_alerts(exam: ExamLists | None) -> Iterator[Alert]:
    if exam is None:
        return
    lists: dict[AlertCode, Iterable[Student]] = {
        AlertCode.STUDENTS_NOT_ADMITTED: exam.not_admitted,
        AlertCode.STUDENTS_CANNOT_REACH: (s for s in exam.at_risk if s.mark == ExamMark.IMPOSSIBLE),
        AlertCode.STUDENTS_BEHIND_PACE: (s for s in exam.at_risk if s.mark == ExamMark.PACE),
    }
    for code, students in lists.items():
        groups = [student.group_id for student in students]
        if groups:
            yield _alert(code, len(groups), groups=len(set(groups)))


def _import_alerts(db: Session, settings: AppSettings) -> Iterator[Alert]:
    today = local_today()
    for source in source_freshness(db, settings.freshness):
        if source.last_import_at is None:
            yield _alert(AlertCode.IMPORT_MISSING, source=source.kind)
        elif source.is_stale:
            days = (today - (source.as_of or local_day(source.last_import_at))).days
            yield _alert(AlertCode.IMPORT_STALE, source=source.kind, days=days)
    success = aliased(ImportBatch)
    repeated = exists().where(
        # A file that nobody could read has no kind: any later success shows that its owner has moved on.
        or_(success.kind == ImportBatch.kind, ImportBatch.kind.is_(None)),
        success.status == ImportStatus.DONE,
        success.created_at > ImportBatch.created_at,
    )
    failures = (
        select(ImportBatch.kind, func.count())
        .where(
            ImportBatch.status == ImportStatus.FAILED,
            ImportBatch.created_at >= utc_now() - FAILED_IMPORT_AGE,
            ~repeated,
        )
        .group_by(ImportBatch.kind)
        .order_by(ImportBatch.kind)
    )
    for kind, count in db.execute(failures):
        yield _alert(AlertCode.IMPORT_FAILED, count, **({"source": kind} if kind else {}))


def _backup_alerts(db: Session) -> Iterator[Alert]:
    """The cron job of the server has stopped, or nobody has set it up in the first week."""
    last = last_backup()
    if last is None:
        first_import = db.scalar(select(func.min(ImportBatch.created_at)))
        if first_import and utc_now() - first_import > BACKUP_SETUP_TIME:
            yield _alert(AlertCode.BACKUP_MISSING)
    elif (age := utc_now() - last) > MAX_BACKUP_AGE:
        yield _alert(AlertCode.BACKUP_STALE, days=age.days)


def _card_alerts(db: Session, month: Filters) -> Iterator[Alert]:
    """On a single day three odd cards would already be an alarm, in a month they are not."""
    quality = data_quality(db, month)
    if quality is None:
        return
    unread, unknown = quality.unrecognized, quality.unknown_course
    if (unread.share or 0) > MAX_DEFECT_SHARE:
        yield _alert(AlertCode.UNRECOGNIZED_CARDS, unread.count, share=unread.share or 0)
    if (unknown.share or 0) > MAX_DEFECT_SHARE:
        # Only what the page behind the alert lists: "bepul kurs" is no course that somebody could enter.
        count = leads_with_unknown_course(db, month)
        if count > MAX_DEFECT_SHARE * quality.cards:
            yield _alert(AlertCode.UNKNOWN_COURSES, count, share=count / quality.cards)
