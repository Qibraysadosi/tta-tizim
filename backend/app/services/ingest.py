"""The ingest API (TZ 4.9): bots send leads and what operators did with them, one by one or in small batches.

A record takes the same way as a message of a Telegram export: card parser, `LeadWriter`, derived fields. A
bot waits for the answer, though, so only the leads and days that a request has changed are recalculated.
"""

from __future__ import annotations

import logging
import re
import threading
from collections import Counter
from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, datetime
from typing import Any, TypeVar

from sqlalchemy import func, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.core.chunks import chunked
from app.models import ApiToken, Lead, LeadEvent
from app.models.enums import EventKind, ParseState
from app.schemas.ingest import EventRecord, IngestResult, LeadRecord, RecordError, Wrong
from app.services.api_tokens import note_use
from app.services.app_settings import AppSettings, load_settings
from app.services.dictionaries import Dictionaries, load_dictionaries
from app.services.duplicates import _connected, link_duplicates
from app.services.importers.service import DATABASE_LOCK, _one_at_a_time
from app.services.importers.telegram_export import COPY_DELAY
from app.services.leads_card import AGES, guess_source, parse_card, place_words
from app.services.leads_state import refresh_leads
from app.services.leads_writer import EventDraft, LeadDraft, LeadWriter, Outcome
from app.services.matching import recompute_matches
from app.services.metrics.daily import rebuild_daily
from app.services.normalize import split_phones

logger = logging.getLogger(__name__)

MAX_WAIT = 20  # seconds; the usual import of a day is over by then
RETRY_AFTER = 10  # seconds
# Every waiting request occupies one of the 40 threads that serve the whole panel.
MAX_WAITING = 20
_waiting = threading.BoundedSemaphore(MAX_WAITING)

# `place_words` tries every part of a phrase: an unlabelled line of 240 words takes it 20 seconds, and all the
# others would have to wait. The name of a course or a district is never that long.
MAX_PHRASE_WORDS = 12

_BOT_CHAT_ID = re.compile(r"^tg:-100(?=\d+:)")
_TELEGRAM_ID = re.compile(r"\d{1,16}", re.ASCII)

R = TypeVar("R")


# --- Leads and events -------------------------------------------------------------------------------------


def add_leads(db: Session, token: ApiToken, records: Sequence[LeadRecord | Wrong]) -> IngestResult:
    """Store new leads and update known ones, all in one transaction that is committed here."""
    right, wrong = _split(records)
    with _exclusively(db):
        note_use(token)
        settings, dictionaries = load_settings(db), load_dictionaries(db)
        writer = LeadWriter(db, dictionaries, settings)
        known = writer.lead_ids({_export_id(record.external_id) for record in right.values()})
        texts = _stored_texts(db, known)

        drafts: dict[int, LeadDraft] = {}
        for index, record in right.items():
            draft = _lead_draft(record, texts, settings, dictionaries)
            if draft:
                drafts[index] = draft
            else:
                wrong[index] = Wrong(record.external_id, "empty_lead")
        leads = _join_copies(db, list(drafts.values()), known)
        known |= writer.lead_ids({lead.thread_external_id for lead in leads if lead.thread_external_id})
        days = _days_of(db, known.values())
        outcomes = writer.upsert_leads(leads).outcomes

        if writer.touched:
            refresh_leads(db, settings, writer.touched)
            relinked = _link_duplicates(db, writer.touched)
            recompute_matches(db, settings.matching, lead_ids=writer.touched)
            rebuild_daily(db, settings, days | _days_of(db, writer.touched | relinked))
    return _result(outcomes, wrong)


def add_events(db: Session, token: ApiToken, records: Sequence[EventRecord | Wrong]) -> IngestResult:
    """Store reactions and comments of known leads, all in one transaction that is committed here."""
    right, wrong = _split(records)
    with _exclusively(db):
        note_use(token)
        settings = load_settings(db)
        writer = LeadWriter(db, load_dictionaries(db), settings)
        drafts = [_event_draft(record) for record in right.values()]
        # An event that is known already may have moved to another day or even to another lead.
        owners = writer.leads_behind({draft.external_id for draft in drafts}).values()
        known = writer.lead_ids({*owners, *(draft.lead_external_id for draft in drafts)})
        days = _days_of(db, known.values())

        outcomes = writer.upsert_events(_keep_earlier_times(db, drafts, known)).outcomes
        for (index, record), outcome in zip(right.items(), outcomes, strict=True):
            if outcome == Outcome.NO_LEAD:
                wrong[index] = Wrong(record.external_id, "lead_not_found", "lead_external_id")

        if writer.touched:  # neither repeated applications nor matches depend on events
            writer.infer_operators()
            refresh_leads(db, settings, writer.touched)
            rebuild_daily(db, settings, days | _days_of(db, writer.touched))
    return _result(outcomes, wrong)


def _split(records: Sequence[R | Wrong]) -> tuple[dict[int, R], dict[int, Wrong]]:
    """Records that passed the first check and those that did not, by their place in the request."""
    right: dict[int, R] = {}
    wrong: dict[int, Wrong] = {}
    for index, record in enumerate(records):
        if isinstance(record, Wrong):
            wrong[index] = record
        else:
            right[index] = record
    return right, wrong


def _result(outcomes: Collection[Outcome], wrong: Mapping[int, Wrong]) -> IngestResult:
    counts = Counter(outcomes)
    return IngestResult(
        accepted=counts[Outcome.NEW] + counts[Outcome.UPDATED],
        repeated=counts[Outcome.UNCHANGED],
        failed=len(wrong),
        errors=[
            RecordError(index=index, external_id=record.external_id, code=record.code, field=record.field)
            for index, record in sorted(wrong.items())
        ],
    )


# --- One request at a time --------------------------------------------------------------------------------


@contextmanager
def _exclusively(db: Session) -> Iterator[None]:
    """A transaction of its own that no import and no other request can interleave with.

    Two writers at once could both add the same lead or count the same day, so the locks of the imports are
    taken here too. An import may last for minutes and a bot cannot wait that long: after `MAX_WAIT` it is
    asked to come back. Nothing is stored then, and sending the same again later is always safe.
    """
    db.commit()  # the token has been read; a waiting request must not keep a connection to the database
    _wait_for_turn()
    try:
        with db.begin():
            if db.get_bind().dialect.name == "postgresql":
                db.execute(select(func.set_config("lock_timeout", f"{MAX_WAIT}s", True)))
                db.execute(select(func.pg_advisory_xact_lock(DATABASE_LOCK)))
            yield
    except OperationalError as error:  # another process holds a lock, or the database is out of reach
        logger.warning("Ingest request put off: %s", type(error.orig).__name__)
        raise _busy() from error
    finally:
        _one_at_a_time.release()


def _wait_for_turn() -> None:
    """Take the lock of this process within `MAX_WAIT`, unless too many requests are waiting already."""
    if _waiting.acquire(blocking=False):
        try:
            if _one_at_a_time.acquire(timeout=MAX_WAIT):
                return
        finally:
            _waiting.release()
    raise _busy()


def _busy() -> ApiError:
    headers = {"Retry-After": str(RETRY_AFTER)}
    return ApiError(503, "busy", headers=headers, retry_after_seconds=RETRY_AFTER)


# --- Records -> drafts ------------------------------------------------------------------------------------


def _export_id(external_id: str) -> str:
    """Bots know a chat as -1001234567890, exports as 1234567890: both must lead to the same lead."""
    return _BOT_CHAT_ID.sub("tg:", external_id)


def _stored_texts(db: Session, known: Mapping[str, int]) -> dict[str, str]:
    """Card texts of known leads by the external ids they were asked for."""
    query = select(Lead.id, Lead.raw_text).where(Lead.id.in_(known.values()))
    texts = dict(db.execute(query).tuples().all())
    return {external_id: texts[lead_id] for external_id, lead_id in known.items()}


def _lead_draft(
    record: LeadRecord, stored_texts: Mapping[str, str], settings: AppSettings, dictionaries: Dictionaries
) -> LeadDraft | None:
    """The lead as the sender describes it; None when the record says nothing about anybody.

    Fields that are given win, the others are read from the card. A record without a card leaves the text that
    is stored already in its place: otherwise a short record would wipe out what an export has brought.
    """
    external_id = _export_id(record.external_id)
    text = record.raw_text or stored_texts.get(external_id, "")
    lookup = dictionaries.courses, dictionaries.districts
    card = parse_card(text, settings.cards)
    phrases = tuple(phrase for phrase in card.words if len(phrase.split()) <= MAX_PHRASE_WORDS)
    card = place_words(replace(card, words=phrases), *lookup)
    given: dict[str, Any] = {
        "raw_name": record.full_name,
        "phones": split_phones("\n".join(record.phones or ())),
        "age": record.age if record.age in AGES else None,
        "raw_district": record.district,
        "raw_course": record.course,
    }
    given = {name: value for name, value in given.items() if value}
    # With nothing left to place, the second call only judges the state of the completed card.
    card = replace(card, **given, words=(), name_guessed=False, course_guessed=False)
    card = place_words(card, *lookup)
    if card.state == ParseState.UNRECOGNIZED and not text:
        return None
    return LeadDraft.from_card(
        card,
        external_id=external_id,
        received_at=record.received_at,
        raw_text=text,
        source=record.source or guess_source(text, formats=settings.cards),
    )


def _join_copies(db: Session, drafts: list[LeadDraft], known: Mapping[str, int]) -> list[LeadDraft]:
    """Recognise posts that the panel knows so far only by their copy in the discussion group.

    This happens when the export of the group is imported before the bot has been able to send the lead. The
    rule is that of the imports: the same text, at most `COPY_DELAY` apart, the closest one. Without it one
    lead would stay two for ever.
    """
    posts = {  # of a repeated id only the last draft counts
        draft.external_id: draft
        for draft in drafts
        if draft.raw_text and draft.external_id.startswith("tg:") and draft.external_id not in known
    }
    if not posts:
        return drafts
    moments = [post.received_at for post in posts.values()]
    query = select(Lead.thread_external_id, Lead.received_at, Lead.raw_text).where(
        Lead.external_id == Lead.thread_external_id,
        Lead.received_at.between(min(moments) - COPY_DELAY, max(moments) + COPY_DELAY),
        Lead.raw_text.in_({post.raw_text for post in posts.values()}),
    )
    copies = db.execute(query).tuples().all()
    found: dict[str, str | None] = {}
    for post in posts.values():
        near = [
            (delay, copy_id)
            for copy_id, copied_at, text in copies
            if text == post.raw_text
            and (delay := abs(copied_at - post.received_at)) <= COPY_DELAY
            and copy_id not in found.values()
        ]
        if near:
            found[post.external_id] = min(near)[1]
    return [replace(draft, thread_external_id=found.get(draft.external_id)) for draft in drafts]


def _event_draft(record: EventRecord) -> EventDraft:
    is_telegram_id = record.actor is not None and _TELEGRAM_ID.fullmatch(record.actor) is not None
    return EventDraft(
        external_id=_export_id(record.external_id),
        lead_external_id=_export_id(record.lead_external_id),
        kind=record.kind,
        occurred_at=record.occurred_at,
        text=record.text or None,
        emoji=record.emoji or None,
        actor=record.actor or None,
        actor_id=record.actor if is_telegram_id else None,
    )


def _keep_earlier_times(db: Session, drafts: list[EventDraft], known: Collection[str]) -> list[EventDraft]:
    """Make room for reactions that were taken off and set again, usually after another call.

    They come under the same id with a later time. As in the imports, only the latest one keeps the id and
    the earlier ones stay in the history as `<id>@<unix time>`: the first answer to a lead must not move.
    """
    times = [
        (draft.external_id, _unix(draft.occurred_at))
        for draft in drafts
        if draft.kind == EventKind.REACTION and draft.lead_external_id in known  # the others are refused
    ]
    query = select(LeadEvent.id, LeadEvent.external_id, LeadEvent.occurred_at).where(
        LeadEvent.external_id.in_({external_id for external_id, _ in times}),
        LeadEvent.time_estimated.is_(False),  # a guess of an import is corrected, not kept
    )
    stored = [(row_id, external_id, _unix(at)) for row_id, external_id, at in db.execute(query)]
    latest: dict[str, int] = {}
    for external_id, at in (*times, *(row[1:] for row in stored)):
        latest[external_id] = max(at, latest.get(external_id, at))
    earlier = {
        f"{external_id}@{at}": row_id for row_id, external_id, at in stored if at < latest[external_id]
    }
    kept = set(db.scalars(select(LeadEvent.external_id).where(LeadEvent.external_id.in_(earlier))))
    for earlier_id in earlier.keys() - kept:
        rename = update(LeadEvent).where(LeadEvent.id == earlier[earlier_id]).values(external_id=earlier_id)
        db.execute(rename, execution_options={"synchronize_session": False})
    return [
        replace(draft, external_id=f"{draft.external_id}@{at}")
        if (at := _unix(draft.occurred_at)) < latest.get(draft.external_id, at)
        else draft
        for draft in drafts
    ]


def _unix(moment: datetime) -> int:
    return int(moment.timestamp())


# --- What a request has changed ---------------------------------------------------------------------------


def _link_duplicates(db: Session, lead_ids: set[int]) -> set[int]:
    """Link repeated applications anew. Returns every lead whose link has changed: an application that arrives
    late, or a corrected phone, also changes leads that are not part of the request."""
    group = _connected(db, lead_ids)
    before = _links(db, group)
    link_duplicates(db, lead_ids)
    after = _links(db, group)
    return {lead_id for lead_id in group if after[lead_id] != before[lead_id]}


def _links(db: Session, lead_ids: Collection[int]) -> dict[int, int | None]:
    query = select(Lead.id, Lead.duplicate_of_id)
    return {
        lead_id: original
        for ids in chunked(lead_ids)
        for lead_id, original in db.execute(query.where(Lead.id.in_(ids)))
    }


def _days_of(db: Session, lead_ids: Collection[int]) -> set[date]:
    """Days whose counters depend on these leads: when they arrived and when somebody worked on them."""
    days: set[date] = set()
    for ids in chunked(lead_ids):
        days.update(db.scalars(select(Lead.received_day).where(Lead.id.in_(ids))))
        days.update(db.scalars(select(LeadEvent.occurred_day).where(LeadEvent.lead_id.in_(ids))))
    return days
