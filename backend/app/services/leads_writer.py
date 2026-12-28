"""Stores leads and what operators did with them; shared by the Telegram import and the ingest API.

Rows are recognised by their external ids, so sending the same data twice changes nothing. Everything is
done in bulk: a few statements per thousand rows, no ORM objects kept in memory. Fields that follow from
events (`current_status`, `first_response_at`, …) are not touched here: hand `LeadWriter.touched` over to
services/leads_state.py and services/duplicates.py.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any, TypeGuard

from sqlalchemy import and_, delete, insert, or_, select, update
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from app.core.chunks import chunked
from app.core.clock import local_day
from app.db.base import FileText
from app.models import Lead, LeadEvent, LeadPhone
from app.models.enums import EventKind, LeadStatus, ParseState, SourceCode
from app.services.app_settings import AppSettings
from app.services.dictionaries import Dictionaries
from app.services.leads_card import ParsedCard, with_stated
from app.services.normalize import PhoneValue, parse_name

CHUNK = 1000
MAX_REACTIONS = 100  # of one emoji on one lead; more can only come from a damaged file
REACTION_MARK = ":r:"  # "<message>:r:<emoji>:<person or #number>"
CUSTOM_EMOJI = "custom"
IDENTITY = ("external_id", "thread_external_id", "received_at", "received_day")
# Without this option SQLAlchemy sends a separate INSERT for every combination of empty columns.
ONE_INSERT = {"render_nulls": True}
JUST_POSTED = timedelta(minutes=1)  # nobody calls a lead that fast: such a time tells nothing
SAME_ACT = timedelta(
    minutes=1
)  # nor twice in a minute: a bot and an export may tell slightly different times

# A bot may know more than the card says. The fields that it has stated differently are remembered in
# `parse_format`, for example "api+name+district": an export that brings the same card must not wipe them out.
API = "api"
STATED = {
    "name": "raw_name",
    "phones": "phones",
    "age": "age",
    "district": "raw_district",
    "course": "raw_course",
}

_EMOJI_VARIANT = re.compile("[\ufe00-\ufe0f\U0001f3fb-\U0001f3ff]")


class Outcome(StrEnum):
    NEW = "new"
    UPDATED = "updated"
    UNCHANGED = "unchanged"
    NO_LEAD = "no_lead"  # an event of a lead that the database does not know


@dataclass(frozen=True, slots=True)
class LeadDraft:
    """A lead as its source describes it: names, course and district are still raw text."""

    external_id: str
    received_at: datetime
    source: SourceCode = SourceCode.OTHER
    raw_text: str = ""
    raw_name: str = ""
    phones: Sequence[PhoneValue] = ()  # in the order of the card
    age: int | None = None
    raw_district: str | None = None
    raw_course: str | None = None
    parse_state: ParseState = ParseState.OK
    parse_format: str | None = None
    # The copy of a channel post in the discussion group. While only the copy is known, both ids are equal.
    thread_external_id: str | None = None
    # The fields were only read from the card: what the sender of the lead has stated wins over them.
    is_reading: bool = False
    # The source was judged by the look of the card: it only replaces an unknown one.
    is_source_guess: bool = False

    @classmethod
    def from_card(cls, card: ParsedCard, **values: Any) -> LeadDraft:
        return cls(
            raw_name=card.raw_name,
            phones=card.phones,
            age=card.age,
            raw_district=card.raw_district,
            raw_course=card.raw_course,
            parse_state=card.state,
            parse_format=card.format,
            **values,
        )


@dataclass(frozen=True, slots=True)
class EventDraft:
    """A comment or a single reaction."""

    external_id: str
    lead_external_id: str
    kind: EventKind
    occurred_at: datetime
    text: str | None = None
    emoji: str | None = None
    actor: str | None = None  # displayed name or @username
    actor_id: str | None = None  # Telegram id: "user123" or "123" for people, "channel123" for the rest
    time_estimated: bool = False


@dataclass(frozen=True, slots=True)
class Reactor:
    """A person named under a reaction."""

    actor: str | None
    actor_id: str
    at: datetime | None


@dataclass(frozen=True, slots=True)
class Reaction:
    """One emoji under a message. The source may name only some of the people, or nobody."""

    emoji: str | None  # None: a custom (premium) emoji that the source does not describe
    count: int
    people: tuple[Reactor, ...] = ()


@dataclass(frozen=True, slots=True)
class ReactionSnapshot:
    """All reactions that stood on one message at one moment."""

    lead_external_id: str
    message_external_id: str
    reactions: tuple[Reaction, ...]
    seen_at: datetime
    guessed_at: datetime  # for reactions whose own time is unknown


@dataclass(slots=True)
class WriteResult:
    """What happened to every draft, in the order of the drafts."""

    outcomes: list[Outcome] = field(default_factory=list)

    def count(self, outcome: Outcome) -> int:
        return self.outcomes.count(outcome)


@dataclass(slots=True)
class SyncResult(WriteResult):
    """The same for reaction snapshots, with the number of single reactions that came and went."""

    added: int = 0
    removed: int = 0


_LEAD_COLUMNS = (
    Lead.external_id,
    Lead.thread_external_id,
    Lead.source_id,
    Lead.received_at,
    Lead.received_day,
    Lead.raw_text,
    Lead.parse_state,
    Lead.parse_format,
    Lead.raw_name,
    Lead.full_name,
    Lead.last_name,
    Lead.first_name,
    Lead.middle_name,
    Lead.name_key,
    Lead.name_level,
    Lead.age,
    Lead.raw_district,
    Lead.district_id,
    Lead.raw_course,
    Lead.course_id,
    Lead.extra_course_ids,
)
_EVENT_COLUMNS = (
    LeadEvent.external_id,
    LeadEvent.lead_id,
    LeadEvent.kind,
    LeadEvent.occurred_at,
    LeadEvent.occurred_day,
    LeadEvent.time_estimated,
    LeadEvent.status_code,
    LeadEvent.emoji,
    LeadEvent.text,
    LeadEvent.operator_id,
    LeadEvent.operator_inferred,
    LeadEvent.raw_actor,
    LeadEvent.raw_actor_id,
    LeadEvent.removed_at,
)
_ACTOR = ("operator_id", "operator_inferred", "raw_actor", "raw_actor_id")
_FILE_TEXTS = {
    column.key: column.type
    for column in (*_LEAD_COLUMNS, *_EVENT_COLUMNS, LeadPhone.raw)
    if isinstance(column.type, FileText)
}
Values = dict[str, Any]


@dataclass(slots=True)
class _LeadRows:
    """One lead ready to be stored; `phones` is None when the stored phones stay."""

    lead: Values
    phones: list[Values] | None
    batch_id: int | None


class LeadWriter:
    """One import or one API call. Flushes but never commits.

    Rows are written past the ORM: `db.expire_all()` is needed before using objects loaded earlier.
    """

    def __init__(
        self, db: Session, dictionaries: Dictionaries, settings: AppSettings, batch_id: int | None = None
    ) -> None:
        self.db = db
        self.dictionaries = dictionaries
        self.batch_id = batch_id
        self.touched: set[int] = set()  # leads whose derived fields must be recomputed
        self._dialect = db.get_bind().dialect
        self._unknown_source = dictionaries.sources[SourceCode.OTHER]
        self._statuses = {emoji_key(e): status for e, status in settings.status_map.reactions.items()}

    # ---------------------------------------------------------------------------------------------- leads
    def upsert_leads(self, drafts: Sequence[LeadDraft], *, refresh: bool = True) -> WriteResult:
        """Add new leads and update known ones. Without `refresh` the content of known leads stays as it is:
        for data that is older than what the database already has."""
        return WriteResult([o for chunk in chunked(drafts, CHUNK) for o in self._write_leads(chunk, refresh)])

    def _write_leads(self, drafts: list[LeadDraft], refresh: bool) -> list[Outcome]:
        final = {draft.external_id: draft for draft in drafts}  # of a repeated id only the last draft counts
        stored = self._stored_leads(drafts)
        phones = self._stored_phones({row["id"] for row in stored.values()})
        new: dict[str, _LeadRows] = {}
        changed: dict[int, _LeadRows] = {}
        outcomes: list[Outcome] = []
        for draft in drafts:
            if final[draft.external_id] is not draft:
                outcomes.append(Outcome.UNCHANGED)
                continue
            row = stored.get(draft.external_id) or stored.get(draft.thread_external_id or "")
            if row is not None and draft.is_reading:
                draft = _with_what_was_stated(draft, row, phones[row["id"]])
            # A lead with stated fields belongs to no import: read from its card again, it would lose them.
            batch_id = None if _is_stated(draft.parse_format) else self.batch_id
            rows = _LeadRows(self._lead_values(draft), self._phone_values(draft.phones), batch_id)
            if row is None:
                new[draft.external_id] = rows
                outcomes.append(Outcome.NEW)
                continue
            _keep_known(rows.lead, row, self._unknown_source, is_guess=draft.is_source_guess)
            if not refresh:
                rows.lead = {**row, **{key: rows.lead[key] for key in IDENTITY}}
            numbers = [(phone["raw"], phone["e164"]) for phone in rows.phones or ()]
            if not refresh or numbers == phones[row["id"]]:
                rows.phones = None
            if rows.phones is None and _same(row, rows.lead):
                outcomes.append(Outcome.UNCHANGED)
                continue
            changed[row["id"]] = rows
            outcomes.append(Outcome.UPDATED)
        self._save_leads(new, changed)
        return outcomes

    def _stored_leads(self, drafts: Iterable[LeadDraft]) -> dict[str, RowMapping]:
        """Known leads by both of their ids."""
        ids = {i for draft in drafts for i in (draft.external_id, draft.thread_external_id) if i}
        query = select(Lead.id, Lead.import_batch_id, *_LEAD_COLUMNS).where(
            or_(Lead.external_id.in_(ids), Lead.thread_external_id.in_(ids))
        )
        stored: dict[str, RowMapping] = {}
        for row in self.db.execute(query).mappings():
            stored |= {i: row for i in (row["external_id"], row["thread_external_id"]) if i}
        return stored

    def _stored_phones(self, lead_ids: Collection[int]) -> dict[int, list[tuple[str, str | None]]]:
        phones: defaultdict[int, list[tuple[str, str | None]]] = defaultdict(list)
        query = select(LeadPhone.lead_id, LeadPhone.raw, LeadPhone.e164).where(
            LeadPhone.lead_id.in_(lead_ids)
        )
        for lead_id, raw, e164 in self.db.execute(query.order_by(LeadPhone.lead_id, LeadPhone.position)):
            phones[lead_id].append((raw, e164))
        return phones

    def _lead_values(self, draft: LeadDraft) -> Values:
        name = parse_name(draft.raw_name)
        courses = self.dictionaries.courses.find_all(draft.raw_course).ids
        return self._as_stored(
            {
                "external_id": draft.external_id,
                "thread_external_id": draft.thread_external_id,
                "source_id": self.dictionaries.sources.get(draft.source, self._unknown_source),
                "received_at": draft.received_at,
                "received_day": local_day(draft.received_at),
                "raw_text": draft.raw_text,
                "parse_state": draft.parse_state,
                "parse_format": draft.parse_format,
                "raw_name": draft.raw_name,
                "full_name": name.full_name,
                "last_name": name.last,
                "first_name": name.first,
                "middle_name": name.middle,
                "name_key": name.key,
                "name_level": name.level,
                "age": draft.age,
                "raw_district": draft.raw_district or None,
                "district_id": self.dictionaries.districts.find(draft.raw_district),
                "raw_course": draft.raw_course or None,
                "course_id": courses[0] if courses else None,
                "extra_course_ids": list(courses[1:]),
            }
        )

    def _phone_values(self, phones: Sequence[PhoneValue]) -> list[Values]:
        """Rows of `lead_phones` in the order of the card. The primary phone is the first valid one: repeated
        applications are recognised by it, so a mistyped first number must not take its place."""
        primary = next((position for position, phone in enumerate(phones) if phone.e164), 0)
        return [
            self._as_stored(
                {
                    "position": position,
                    "e164": phone.e164,
                    "raw": phone.raw,
                    "is_primary": position == primary,
                    "is_valid": phone.e164 is not None,
                }
            )
            for position, phone in enumerate(phones)
        ]

    def _as_stored(self, values: Values) -> Values:
        """Texts the way their columns will keep them (cut to the length), otherwise the next import would
        see a difference in every overlong text."""
        cut = {
            key: column.process_bind_param(values[key], self._dialect)
            for key, column in _FILE_TEXTS.items()
            if key in values
        }
        return values | cut

    def _save_leads(self, new: dict[str, _LeadRows], changed: dict[int, _LeadRows]) -> None:
        phones: list[Values] = []
        if new:
            inserted = self.db.execute(
                insert(Lead).returning(Lead.id, Lead.external_id),
                [rows.lead | {"import_batch_id": rows.batch_id} for rows in new.values()],
                execution_options=ONE_INSERT,
            )
            for lead_id, external_id in inserted:
                self.touched.add(lead_id)
                phones += [phone | {"lead_id": lead_id} for phone in new[external_id].phones or ()]
        if changed:
            changes = [
                rows.lead | {"id": lead_id, "import_batch_id": rows.batch_id}
                for lead_id, rows in changed.items()
            ]
            self.db.execute(update(Lead), changes)
            self.touched |= changed.keys()
            renewed = {lead_id: rows.phones for lead_id, rows in changed.items() if rows.phones is not None}
            if renewed:
                self.db.execute(delete(LeadPhone).where(LeadPhone.lead_id.in_(renewed)))
            phones += [phone | {"lead_id": lead_id} for lead_id, own in renewed.items() for phone in own]
        if phones:
            self.db.execute(insert(LeadPhone), phones, execution_options=ONE_INSERT)

    # --------------------------------------------------------------------------------------------- events
    def upsert_events(self, drafts: Sequence[EventDraft], *, refresh: bool = True) -> WriteResult:
        """Add new events and update known ones; `refresh` as in `upsert_leads`."""
        return WriteResult(
            [o for chunk in chunked(drafts, CHUNK) for o in self._write_events(chunk, refresh)]
        )

    def _write_events(self, drafts: list[EventDraft], refresh: bool) -> list[Outcome]:
        final = {_moment_key(draft): draft for draft in drafts}
        leads = self.lead_ids({draft.lead_external_id for draft in drafts})
        plan = _EventPlan(self._stored_events(drafts, leads))
        outcomes: list[Outcome] = []
        for draft in drafts:
            lead_id = leads.get(draft.lead_external_id)
            if lead_id is None:
                outcomes.append(Outcome.NO_LEAD)
            elif final[_moment_key(draft)] is not draft or (draft.external_id in plan.rows and not refresh):
                outcomes.append(Outcome.UNCHANGED)
            elif draft.kind == EventKind.REACTION:
                outcomes.append(plan.put_reaction(self._event_values(draft, lead_id), stands=False))
            else:
                outcomes.append(plan.put(self._event_values(draft, lead_id)))
        self._save_events(plan)
        return outcomes

    def _stored_events(self, drafts: Sequence[EventDraft], leads: Mapping[str, int]) -> list[RowMapping]:
        """What is known under the ids of these events. A reaction may have been set at several times, so all
        others under the same leads are needed, too, and whatever stands in the way of an id that one of them
        may get now, even under another lead."""
        query = select(LeadEvent.id, *_EVENT_COLUMNS)
        ids = {key for draft in drafts for key in (draft.external_id, _moment_key(draft))}
        rows = list(self.db.execute(query.where(LeadEvent.external_id.in_(ids))).mappings())
        reactions = {draft.lead_external_id for draft in drafts if draft.kind == EventKind.REACTION}
        if reactions:
            lead_ids = {leads[i] for i in reactions if i in leads} | {row["lead_id"] for row in rows}
            others = query.where(
                or_(
                    and_(LeadEvent.lead_id.in_(lead_ids), LeadEvent.kind == EventKind.REACTION),
                    LeadEvent.external_id.in_(
                        {_earlier_id(row["external_id"], row["occurred_at"]) for row in rows}
                    ),
                )
            )
            rows += [row for row in self.db.execute(others).mappings() if row["external_id"] not in ids]
        return rows

    def lead_ids(self, external_ids: Collection[str]) -> dict[str, int]:
        """Ids of the leads known under these external ids (of the post or of its copy)."""
        found: dict[str, int] = {}
        for ids in chunked(external_ids, CHUNK):
            query = select(Lead.id, Lead.external_id, Lead.thread_external_id).where(
                or_(Lead.external_id.in_(ids), Lead.thread_external_id.in_(ids))
            )
            for lead_id, external_id, thread_id in self.db.execute(query):
                found |= {i: lead_id for i in (external_id, thread_id) if i}
        return found

    def leads_behind(self, external_ids: Collection[str]) -> dict[str, str]:
        """External ids of the leads that these posts, copies of posts or comments belong to."""
        found: dict[str, str] = {}
        for ids in chunked(external_ids, CHUNK):
            posts = select(Lead.external_id, Lead.thread_external_id).where(
                or_(Lead.external_id.in_(ids), Lead.thread_external_id.in_(ids))
            )
            for external_id, thread_id in self.db.execute(posts):
                found |= {i: external_id for i in (external_id, thread_id) if i in ids}
            comments = (
                select(LeadEvent.external_id, Lead.external_id)
                .join(Lead, Lead.id == LeadEvent.lead_id)
                .where(LeadEvent.external_id.in_(ids))
            )
            found |= dict(self.db.execute(comments).tuples().all())
        return found

    def _event_values(self, draft: EventDraft, lead_id: int) -> Values:
        actor_id = _person_id(draft.actor_id)
        return self._as_stored(
            {
                "external_id": draft.external_id,
                "lead_id": lead_id,
                "kind": draft.kind,
                "occurred_at": draft.occurred_at,
                "occurred_day": local_day(draft.occurred_at),
                "time_estimated": draft.time_estimated,
                "status_code": self.status_of(draft.emoji),
                "emoji": draft.emoji,
                "text": draft.text,
                "operator_id": self._operator(draft.actor, actor_id),
                "operator_inferred": False,
                "raw_actor": draft.actor or None,
                "raw_actor_id": actor_id,
                "removed_at": None,
            }
        )

    def status_of(self, emoji: str | None) -> LeadStatus | None:
        """Meaning of a reaction by the owner's table; None for emoji that are not in it."""
        return self._statuses.get(emoji_key(emoji))

    def _operator(self, actor: str | None, actor_id: str | None) -> int | None:
        return self.dictionaries.operators.find(
            telegram_id=int(actor_id) if actor_id and actor_id.isdecimal() else None,
            username=actor if actor and actor.startswith("@") else None,
            name=actor,
        )

    def _save_events(self, plan: _EventPlan) -> None:
        batch = {"import_batch_id": self.batch_id}
        if plan.dropped:
            self.db.execute(delete(LeadEvent).where(LeadEvent.id.in_(plan.dropped)))
        if plan.changed:  # before the new ones: a renamed row makes room for a row with its old id
            self.db.execute(update(LeadEvent), [values | batch for values in plan.changed.values()])
        if plan.new:
            rows = [values | batch for values in plan.new]
            self.db.execute(insert(LeadEvent), rows, execution_options=ONE_INSERT)
        self.touched |= plan.leads

    # ------------------------------------------------------------------------------------------ reactions
    def sync_reactions(self, snapshots: Sequence[ReactionSnapshot]) -> SyncResult:
        """Bring reactions to the state of the snapshots.

        New ones are added; one that is gone stays in the history with `removed_at`; one that came back is
        revived.
        """
        result = SyncResult()
        for chunk in chunked(snapshots, CHUNK):
            self._sync_chunk(chunk, result)
        return result

    def _sync_chunk(self, snapshots: list[ReactionSnapshot], result: SyncResult) -> None:
        leads = self.lead_ids({snapshot.lead_external_id for snapshot in snapshots})
        query = select(LeadEvent.id, *_EVENT_COLUMNS).where(
            LeadEvent.lead_id.in_(set(leads.values())), LeadEvent.kind == EventKind.REACTION
        )
        stored: defaultdict[int, list[RowMapping]] = defaultdict(list)
        for row in self.db.execute(query).mappings():
            stored[row["lead_id"]].append(row)
        plan = _EventPlan(row for rows in stored.values() for row in rows)
        for snapshot in snapshots:
            lead_id = leads.get(snapshot.lead_external_id)
            if lead_id is None:
                result.outcomes.append(Outcome.NO_LEAD)
                continue
            size = plan.size
            result.removed += self._compare(plan, snapshot, lead_id, stored[lead_id])
            result.outcomes.append(Outcome.UPDATED if plan.size > size else Outcome.UNCHANGED)
        result.added += len(plan.new)
        self._save_events(plan)

    def _compare(
        self, plan: _EventPlan, snapshot: ReactionSnapshot, lead_id: int, rows: list[RowMapping]
    ) -> int:
        """Plan the changes of one message; returns how many reactions are gone.

        A lead has two messages, the channel post and its copy in the group. Nameless reactions of one are
        dropped when somebody is named for the same emoji on the other: it is most likely the same act.

        A bot reports reactions as they are set. Those that are later than the last moment of the export are
        not missing from it because they were taken off: they stay.
        """
        prefix = f"{snapshot.message_external_id}{REACTION_MARK}"
        here = {row["external_id"]: row for row in rows if row["external_id"].startswith(prefix)}
        named_elsewhere = {
            _emoji_of(row)
            for row in rows
            if row["external_id"] not in here and row["raw_actor_id"] and not row["removed_at"]
        }
        standing: set[str] = set()
        for reaction in snapshot.reactions:
            is_named_elsewhere = emoji_key(reaction.emoji) in named_elsewhere
            drafts, kept = _standing(snapshot, reaction, here, is_named_elsewhere)
            standing |= kept
            for draft in drafts:
                values = self._event_values(draft, lead_id)
                plan.put_reaction(values, stands=True)
                standing.add(values["external_id"])  # another one when the reaction was set again since
        named = {emoji_key(reaction.emoji) for reaction in snapshot.reactions if reaction.people}
        gone = 0
        for row in rows:
            if row["external_id"] in standing:
                continue
            if row["raw_actor_id"] is None and _emoji_of(row) in named:
                plan.drop(row)
            elif row["external_id"] in here and row["removed_at"] is None and _is_seen(snapshot, row):
                plan.rewrite(plan.rows[row["external_id"]], removed_at=snapshot.seen_at)
                gone += 1
        return gone

    def infer_operators(self) -> None:
        """Guess who set the reactions that the source shows without a name (TZ 4.9): the author of the
        nearest comment under the same lead. Call it when all events of an import are written.

        A guessed time that is that of the post itself tells nothing about the real one, so such a reaction
        also takes over the time of that comment.

        People whose work is not counted are passed over. A bot that answers under every post would get all
        reactions of the channel, and the leads would lose their status together with them.
        """
        for ids in chunked(sorted(self.touched), CHUNK):
            query = (
                select(
                    LeadEvent.id,
                    LeadEvent.lead_id,
                    LeadEvent.occurred_at,
                    LeadEvent.time_estimated,
                    LeadEvent.operator_id,
                    Lead.received_at,
                )
                .join(Lead, Lead.id == LeadEvent.lead_id)
                .where(
                    LeadEvent.lead_id.in_(ids),
                    LeadEvent.kind == EventKind.REACTION,
                    LeadEvent.raw_actor.is_(None),
                    LeadEvent.raw_actor_id.is_(None),
                )
            )
            nameless = self.db.execute(query).all()
            comments = self._comment_authors({row.lead_id for row in nameless})
            changes = []
            for row in nameless:
                at, operator_id = min(
                    comments[row.lead_id],
                    key=lambda comment: abs(comment[0] - row.occurred_at),
                    default=(row.occurred_at, None),
                )
                if not row.time_estimated or row.occurred_at - row.received_at > JUST_POSTED:
                    at = row.occurred_at
                if (at, operator_id) != (row.occurred_at, row.operator_id):
                    changes.append(
                        {
                            "id": row.id,
                            "occurred_at": at,
                            "occurred_day": local_day(at),
                            "operator_id": operator_id,
                            "operator_inferred": operator_id is not None,
                        }
                    )
            if changes:
                self.db.execute(update(LeadEvent), changes)

    def _comment_authors(self, lead_ids: Collection[int]) -> dict[int, list[tuple[datetime, int | None]]]:
        comments: defaultdict[int, list[tuple[datetime, int | None]]] = defaultdict(list)
        if lead_ids:
            query = (
                select(LeadEvent.lead_id, LeadEvent.occurred_at, LeadEvent.operator_id)
                .where(LeadEvent.lead_id.in_(lead_ids), LeadEvent.kind == EventKind.COMMENT)
                .order_by(LeadEvent.occurred_at, LeadEvent.id)
            )
            for lead_id, at, operator_id in self.db.execute(query):
                if operator_id not in self.dictionaries.operators.not_counted:
                    comments[lead_id].append((at, operator_id))
        return comments


def _standing(
    snapshot: ReactionSnapshot, reaction: Reaction, stored: Mapping[str, RowMapping], is_named_elsewhere: bool
) -> tuple[list[EventDraft], set[str]]:
    """Reactions with one emoji that stand now: drafts of those the source tells about, and external ids of
    stored ones that stay although the source does not mention them.

    Telegram names only the latest few people. Those known from earlier snapshots are taken for some of the
    others, the latest first, and only the rest is stored without a name.
    """
    prefix = f"{snapshot.message_external_id}{REACTION_MARK}{emoji_key(reaction.emoji)}:"
    people = {f"{prefix}{_person_id(person.actor_id)}": person for person in reaction.people}
    unnamed = max(min(reaction.count, MAX_REACTIONS) - len(people), 0)
    earlier = [
        row
        for key, row in stored.items()
        if key.startswith(prefix)
        and key not in people
        and row["raw_actor_id"]
        and not row["removed_at"]
        and _is_seen(snapshot, row)
    ]
    earlier.sort(key=lambda row: row["occurred_at"], reverse=True)
    kept = {row["external_id"] for row in earlier[:unnamed]}
    if not is_named_elsewhere:
        for number in range(1, unnamed - len(kept) + 1):
            people[f"{prefix}#{number}"] = Reactor(actor=None, actor_id="", at=None)
    drafts = [
        EventDraft(
            external_id=external_id,
            lead_external_id=snapshot.lead_external_id,
            kind=EventKind.REACTION,
            occurred_at=person.at or snapshot.guessed_at,
            emoji=reaction.emoji,
            actor=person.actor,
            actor_id=person.actor_id,
            time_estimated=person.at is None,
        )
        for external_id, person in people.items()
    ]
    return drafts, kept


def _is_seen(snapshot: ReactionSnapshot, row: RowMapping) -> bool:
    """False for reactions that are later than the snapshot, which can tell nothing about them.

    A guessed time does not count: it may be that of a comment from a newer export of the other chat. Only
    exports leave the time open, so a reaction without one was seen by an export before this one.
    """
    return bool(row["time_estimated"] or row["occurred_at"] <= snapshot.seen_at)


class _EventPlan:
    """Rows to insert, to rewrite and to delete, collected for one bulk statement each.

    `rows` are the events as they will be, by their external ids; those with an `id` are stored already.
    """

    def __init__(self, rows: Iterable[RowMapping]) -> None:
        self.rows: dict[str, Values] = {row["external_id"]: dict(row) for row in rows}
        self.new: list[Values] = []
        self.changed: dict[int, Values] = {}
        self.dropped: list[int] = []
        self.leads: set[int] = set()

    @property
    def size(self) -> int:
        return len(self.new) + len(self.changed) + len(self.dropped)

    def put(self, values: Values) -> Outcome:
        """Add an event, or bring the known one with this id up to date."""
        row = self.rows.get(values["external_id"])
        if row is None:
            self.new.append(values)
            self.rows[values["external_id"]] = values
            self.leads.add(values["lead_id"])
            return Outcome.NEW
        if values["time_estimated"]:  # an estimate never replaces what is already known
            values |= {key: row[key] for key in ("occurred_at", "occurred_day", "time_estimated")}
        # Neither does a source that knows less about the person: a nameless one, or a bot that has only the
        # @username while an export has told the id.
        if values["raw_actor_id"] is None and (row["raw_actor_id"] or values["raw_actor"] is None):
            values |= {key: row[key] for key in _ACTOR}
        if _same(row, values):
            return Outcome.UNCHANGED
        self.rewrite(row, **values)
        return Outcome.UPDATED

    def put_reaction(self, values: Values, *, stands: bool) -> Outcome:
        """A person can take a reaction off and set it again, usually after another call. Only the latest time
        keeps the id, in whatever order they become known. The earlier ones stay in the history under
        `<id>@<unix time>`: the first answer to a lead must not move.

        An export shows what `stands` under the message. A bot only tells that the reaction was set: when it
        repeats that, the reaction does not come back if an export has shown since that it was taken off.
        """
        row = self.rows.get(values["external_id"])
        is_exact = row is not None and not (row["time_estimated"] or values["time_estimated"])
        if row is None or row["kind"] != EventKind.REACTION or not is_exact:
            return self.put(values)
        at, known_at = values["occurred_at"], row["occurred_at"]
        if not stands and row["removed_at"] and at <= row["removed_at"]:
            values["removed_at"] = row["removed_at"]
        if abs(at - known_at) <= SAME_ACT:
            # The time in an export is that of Telegram, but a bot may have looked at its own clock.
            if not stands:
                values |= {key: row[key] for key in ("occurred_at", "occurred_day", "removed_at")}
        elif at < known_at:
            self._put_earlier(values)
        elif (earlier_id := _earlier_id(row["external_id"], known_at)) not in self.rows:
            self.rewrite(row, external_id=earlier_id, removed_at=min(row["removed_at"] or at, at))
        return self.put(values)

    def _put_earlier(self, values: Values) -> None:
        """Prepare a reaction that was set again since: it ended before the next time, and the one before it
        ended before this one."""
        own_id, at = values["external_id"], values["occurred_at"]
        values["external_id"] = _earlier_id(own_id, at)
        if known := self.rows.get(values["external_id"]):
            values["removed_at"] = known["removed_at"]
            return
        times = [row for key, row in self.rows.items() if key == own_id or key.startswith(f"{own_id}@")]
        values["removed_at"] = min(row["occurred_at"] for row in times if row["occurred_at"] > at)
        for row in times:
            if row["occurred_at"] < at and (row["removed_at"] is None or row["removed_at"] > at):
                self.rewrite(row, removed_at=at)

    def rewrite(self, row: Values, **values: Any) -> None:
        self.leads |= {row["lead_id"], (row | values)["lead_id"]}
        del self.rows[row["external_id"]]
        row |= values
        self.rows[row["external_id"]] = row
        if "id" in row:
            self.changed[row["id"]] = row

    def drop(self, row: RowMapping) -> None:
        self.dropped.append(row["id"])
        self.leads.add(row["lead_id"])


def _unix(moment: datetime) -> int:
    return int(moment.timestamp())


def _earlier_id(external_id: str, moment: datetime) -> str:
    return f"{external_id}@{_unix(moment)}"


def _moment_key(draft: EventDraft) -> str:
    """Drafts with the same key tell about the same act; a reaction may have been set at several times."""
    is_reaction = draft.kind == EventKind.REACTION
    return _earlier_id(draft.external_id, draft.occurred_at) if is_reaction else draft.external_id


def emoji_key(emoji: str | None) -> str:
    """The same reaction may be written with or without a variation selector or a skin tone."""
    return _EMOJI_VARIANT.sub("", emoji.strip()) if emoji else CUSTOM_EMOJI


def _emoji_of(row: RowMapping) -> str:
    return emoji_key(row["emoji"])


def _person_id(raw: str | None) -> str | None:
    """`user123` and `123` are the same person; ids of chats and channels keep their prefix."""
    return (raw or "").removeprefix("user") or None


def _same(row: Mapping[Any, Any], values: Values) -> bool:
    return all(row[key] == value for key, value in values.items())


def stated_format(names: Collection[str]) -> str:
    """`parse_format` of a lead whose sender has stated these fields (keys of `STATED`)."""
    return "+".join((API, *names))


def _is_stated(parse_format: str | None) -> TypeGuard[str]:
    return parse_format is not None and parse_format.startswith(f"{API}+")


def _with_what_was_stated(
    draft: LeadDraft, row: RowMapping, phones: Sequence[tuple[str, str | None]]
) -> LeadDraft:
    """The reading of a card, completed by the fields that the sender of the lead has stated.

    When nothing tells which ones these are, everything that is stored may be: only gaps are filled.
    """
    if row["import_batch_id"] is not None:
        return draft
    known: str | None = row["parse_format"]
    names = known.split("+") if _is_stated(known) else [] if known else [*STATED]
    stored = dict(row) | {"phones": [PhoneValue(raw, e164) for raw, e164 in phones]}
    stated = {name: stored[column] for name, column in STATED.items() if name in names and stored[column]}
    if not stated:
        return draft
    fields: dict[str, Any] = {STATED[name]: value for name, value in stated.items()}
    read: dict[str, Any] = {column: getattr(draft, column) for column in STATED.values()}
    state = with_stated(ParsedCard(**read), fields).state
    return replace(draft, **fields, parse_state=state, parse_format=stated_format(stated))


def _keep_known(values: Values, row: RowMapping, unknown_source: int, *, is_guess: bool) -> None:
    """A copy in the discussion group never overrides what the channel post itself has told, and a guess never
    the source that a bot or the user has named."""
    if values["thread_external_id"] is None:
        values["thread_external_id"] = row["thread_external_id"]
    if values["external_id"] == values["thread_external_id"]:
        values |= {key: row[key] for key in ("external_id", "received_at", "received_day")}
    if values["source_id"] == unknown_source or (is_guess and row["source_id"] != unknown_source):
        values["source_id"] = row["source_id"]
