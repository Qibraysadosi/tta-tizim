"""Imports leads, comments and reactions from chat exports of Telegram Desktop (TZ 2.1 and 4.9).

Two chats matter: the channel with lead cards and its discussion group. Telegram puts a copy of every
channel post into the group; operators comment under the copy and set reactions on it. The two exports may
come in any order or alone. The format names the channel of a copy but not the post, so both halves of a
lead are joined by text and time. What an export cannot tell is listed in docs/IMPORT-TELEGRAM.md.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utc_now
from app.models import ImportBatch, Lead
from app.models.enums import EventKind, ImportKind, ImportStatus, ParseState, SourceCode
from app.services.importers.base import ImportContext, ImportFailed
from app.services.importers.telegram_reader import (
    BadMessage,
    Message,
    UnsupportedMessage,
    bare_id,
    document_names,
    open_document,
    read_entries,
    read_message,
)
from app.services.leads_card import (
    CardFormats,
    ParsedCard,
    guess_source,
    may_be_card,
    parse_card,
    place_words,
)
from app.services.leads_writer import EventDraft, LeadDraft, LeadWriter, Outcome, ReactionSnapshot

CHUNK = 1000  # messages that are processed and written together
COPY_DELAY = timedelta(minutes=5)  # a copy with the same text is at most this far away from its post
SAME_MOMENT = timedelta(seconds=10)  # when the text was edited in between, the times must be this close
AT_ONCE = timedelta(seconds=1)  # the pictures of an album are separate messages of one moment
# Whether a chat is about leads is seen from its first posts and then from every tenth one: a channel may have
# served another purpose in its first months.
SAMPLE, SAMPLE_STEP = 50, 10
MIN_JUDGED = 10  # cards; with fewer of them a single chat is never refused
MIN_REPEATED = 3  # new cards with the same unknown label; what stands in fewer may be somebody's name
MAX_CHAT_ID, MAX_TITLE = 20, 200  # characters
PRIVATE_CHATS = ("personal_chat", "bot_chat", "saved_messages", "replies", "verification_codes")


@dataclass(slots=True)
class ChatInfo:
    """What the first pass over the file learns about a chat."""

    id: str = ""
    name: str = ""
    type: str = ""
    messages: int = 0
    seen: int = 0  # messages that would be cards if the chat was about leads
    posts: int = 0  # the examined ones among them
    cards: int = 0  # how many of them are cards
    named: int = 0  # how many of these name a person behind a label ("Ism: …")
    phones: set[str] = field(default_factory=set)  # all of the cards
    last_at: datetime | None = None  # the latest moment in the file: the export is not older than this

    @property
    def is_channel(self) -> bool:
        return self.type.endswith("channel")

    @property
    def is_private(self) -> bool:
        return self.type in PRIVATE_CHATS

    @property
    def is_about_leads(self) -> bool:
        """Is this one of the chats to take from a whole account? At least half of its posts are cards, many
        of them say who the person is, and the people are different ones. Adverts of courses look like cards,
        too, but all of them have the same phone; those of vacancies name nobody."""
        is_full = 0 < self.posts <= min(self.cards * 2, self.named * 4)
        return not self.is_private and is_full and self.cards <= len(self.phones) * 2

    @property
    def is_advertising(self) -> bool:
        """The same phone in card after card, and hardly a name: the public channel of the centre. A new
        channel may begin with a few tests of the bot, but these say who has sent them."""
        return self.cards >= max(MIN_JUDGED, len(self.phones) * 4, self.named * 4)

    def examine(self, message: Message, formats: CardFormats) -> None:
        """Note how fresh the chat is and whether its posts look like lead cards."""
        moments = (person.at for reaction in message.reactions for person in reaction.people)
        self.last_at = max(filter(None, (self.last_at, message.at, message.edited_at, *moments)))
        if self.is_private or not message.text or not (self.is_channel or message.is_copy):
            return
        self.seen += 1
        if self.seen > SAMPLE and self.seen % SAMPLE_STEP:
            return
        card = parse_card(message.text, formats)
        self.posts += 1
        if card.state == ParseState.OK and card.phones:
            self.cards += 1
            self.named += bool(card.raw_name) and not card.name_guessed
            self.phones.update(phone.e164 or phone.raw for phone in card.phones)


def scan(path: Path, name: str | None, formats: CardFormats) -> dict[int, ChatInfo]:
    """First pass: which chats a document has, how fresh they are and whether they hold lead cards."""
    chats: defaultdict[int, ChatInfo] = defaultdict(ChatInfo)
    with open_document(path, name) as source:
        for number, key, value in read_entries(source):
            if key == "id":
                chats[number].id = bare_id(value)[:MAX_CHAT_ID]
            elif key in ("name", "type"):
                setattr(chats[number], key, str(value or "")[:MAX_TITLE])
            elif key == "messages":
                chat = chats[number]
                chat.messages += 1
                try:
                    chat.examine(read_message(value), formats)
                except BadMessage:
                    continue  # reported by the second pass
    return {number: chat for number, chat in chats.items() if chat.id}


class TelegramImporter:
    kind = ImportKind.TELEGRAM

    def run(self, ctx: ImportContext) -> None:
        documents = {name: scan(ctx.path, name, ctx.settings.cards) for name in document_names(ctx.path)}
        if not any(documents.values()):
            raise ImportFailed("telegram_not_export")
        # Whoever exports a single chat has chosen it. Only what cannot be right is refused: there is no way
        # to take back the leads that an import has made out of adverts.
        single = [chats[0] for chats in documents.values() if 0 in chats]
        if any(chat.is_private for chat in single):
            raise ImportFailed("telegram_private_chat")
        if any(chat.is_advertising for chat in single):
            raise ImportFailed("telegram_no_cards")
        job = _Job(ctx)
        for name, chats in documents.items():
            chosen = {
                number: _ChatImport(job, chat)
                for number, chat in chats.items()
                if number == 0 or chat.is_about_leads
            }
            _read_chats(ctx.path, name, chosen)
        job.finish()


def _read_chats(path: Path, name: str | None, chosen: Mapping[int, _ChatImport]) -> None:
    """Second pass: hand the messages of the chosen chats over, one chat after the other."""
    current: _ChatImport | None = None
    with open_document(path, name) as source:
        for number, key, value in read_entries(source):
            if key != "messages" or number not in chosen:
                continue
            if current and current is not chosen[number]:
                current.flush()
            current = chosen[number]
            current.add(value)
    if current:
        current.flush()


class _Job:
    """What all chats of one import share: the writer, the options and the counters."""

    def __init__(self, ctx: ImportContext) -> None:
        self.ctx = ctx
        self.db: Session = ctx.db
        self.dictionaries = ctx.dictionaries
        self.report = ctx.report
        self.formats = ctx.settings.cards
        self.writer = LeadWriter(ctx.db, ctx.dictionaries, ctx.settings, ctx.batch.id)
        self.source = _chosen_source(ctx.options)
        self.last_seen = _last_seen(ctx.db)
        self.chats: list[dict[str, Any]] = []
        self.cards: Counter[str] = Counter()
        self.leads: Counter[str] = Counter()
        self.comments: Counter[str] = Counter()
        self.reactions: Counter[str] = Counter()
        self.skipped: Counter[str] = Counter()
        self.unknown_emoji: Counter[str] = Counter()
        self.missing: Counter[str] = Counter()
        self.unknown_labels: Counter[str] = Counter()
        self.other_people = 0

    def examine_new(self, card: ParsedCard) -> None:
        """Remember what a new card does not tell. Most likely it stands behind a label that is not in the
        settings, so these are counted, too: the user can add the word there."""
        fields = {"course": card.raw_course, "district": card.raw_district}
        missing = [name for name, value in fields.items() if not value]
        self.missing.update(missing)
        if missing:
            self.unknown_labels.update({" ".join(label.split()) for label, _ in card.unknown})
        self.other_people += card.people - 1

    def count(self, outcome: Outcome) -> None:
        """Every message of the file is one row of the import history."""
        if outcome == Outcome.NEW:
            self.report.new += 1
        elif outcome == Outcome.UPDATED:
            self.report.updated += 1
        else:
            self.skip(outcome)

    def skip(self, reason: str) -> None:
        self.report.skipped += 1
        self.skipped[reason] += 1

    def finish(self) -> None:
        is_unreadable = 0 < self.report.failed == self.report.total
        if not self.leads and not self.comments and not is_unreadable:
            raise ImportFailed("telegram_no_cards")
        self.writer.infer_operators()
        self.ctx.touched_leads |= self.writer.touched
        self.report.summary |= {
            "chats": self.chats,
            "cards": _plain(self.cards),
            "leads": _plain(self.leads),
            "comments": _plain(self.comments),
            "reactions": _plain(self.reactions),
            "skipped": _plain(self.skipped),
            "unknown_emoji": _plain(self.unknown_emoji),
            "missing": _plain(self.missing),
            "unknown_labels": {
                label: number
                for label, number in _plain(self.unknown_labels).items()
                if number >= MIN_REPEATED
            },
            "other_people": self.other_people,
        }


def _plain(counter: Counter[str], limit: int = 20) -> dict[str, int]:
    """For the JSON column: the largest counters that are not zero, with ordinary strings as keys."""
    return {str(key): number for key, number in counter.most_common(limit) if number}


def _chosen_source(options: Mapping[str, Any]) -> SourceCode | None:
    """The option `source` marks all leads of the file; without it the source is guessed card by card."""
    try:
        return SourceCode(options["source"]) if options.get("source") else None
    except ValueError as error:
        raise ImportFailed("telegram_bad_source") from error


def _last_seen(db: Session) -> dict[str, str]:
    """For every chat the latest moment that earlier imports have covered."""
    query = select(ImportBatch.summary).where(
        ImportBatch.kind == ImportKind.TELEGRAM, ImportBatch.status == ImportStatus.DONE
    )
    latest: dict[str, str] = {}
    for summary in db.scalars(query):
        for chat in summary.get("chats", ()):
            latest[chat["id"]] = max(latest.get(chat["id"], ""), chat["last_at"])
    return latest


class Post(NamedTuple):
    """A message that is a lead."""

    message: Message
    card: ParsedCard
    source: SourceCode


class StoredHalf(NamedTuple):
    """A lead of which only the channel post or only the copy in the group is known."""

    external_id: str
    thread_external_id: str | None
    received_at: datetime
    raw_text: str


def find_halves(messages: Iterable[Message], stored: Iterable[StoredHalf]) -> dict[int, StoredHalf]:
    """Pair new messages with stored halves of the same lead: message id -> the half.

    The text must be equal and the times at most `COPY_DELAY` apart. The closest one wins, so a person who
    sent the same form twice still has two leads. If the text was edited between the two exports, the only
    remaining half of the same few seconds is taken.
    """
    free: defaultdict[str, list[StoredHalf]] = defaultdict(list)
    for half in stored:
        free[comparable(half.raw_text)].append(half)
    pairs: dict[int, StoredHalf] = {}
    unpaired: list[Message] = []
    for message in messages:
        same_text = free[comparable(message.text)]
        options = [half for half in same_text if _may_belong(message, half, COPY_DELAY)]
        if options:
            pairs[message.id] = min(options, key=lambda half: abs(half.received_at - message.at))
            same_text.remove(pairs[message.id])
        else:
            unpaired.append(message)
    rest = [half for halves in free.values() for half in halves]
    for message in unpaired:
        options = [half for half in rest if _may_belong(message, half, SAME_MOMENT)]
        if len(options) == 1:
            pairs[message.id] = options[0]
            rest.remove(options[0])
    return pairs


def comparable(text: str) -> str:
    return " ".join(text.split()).casefold()


def _may_belong(message: Message, half: StoredHalf, delay: timedelta) -> bool:
    """A copy names its channel, so it can only belong to a post of that channel."""
    return abs(half.received_at - message.at) <= delay and (
        not message.is_copy or half.external_id.startswith(f"tg:{bare_id(message.sender_id)}:")
    )


class _ChatImport:
    """Turns the messages of one chat into leads, comments and reactions, chunk by chunk."""

    def __init__(self, job: _Job, chat: ChatInfo) -> None:
        self.job = job
        self.chat = chat
        self.position = 0
        self.buffer: list[tuple[int, Any]] = []
        # Lead (external id) of every message that belongs to one. Messages of other chats have string keys.
        self.threads: dict[int | str, str] = {}
        self.chatter: set[int] = set()  # messages outside of all threads
        # One damaged date in the future must not make all later exports look old.
        self.seen_at = min(chat.last_at or utc_now(), utc_now())
        last_at = self.seen_at.isoformat() if chat.last_at else ""
        # An export older than what is already known may add rows, but it must not turn the clock back. An
        # archive may hold several exports of one chat, in any order.
        self.is_fresh = last_at >= job.last_seen.get(chat.id, "")
        job.last_seen[chat.id] = max(last_at, job.last_seen.get(chat.id, ""))
        self.answered: dict[tuple[str, str], datetime] = {}  # (lead, person) -> time of the last answer
        job.chats.append(
            {
                "id": chat.id,
                "name": chat.name,
                "type": chat.type,
                "messages": chat.messages,
                "last_at": last_at,
                "is_older": not self.is_fresh,
            }
        )

    def add(self, raw: Any) -> None:
        self.position += 1
        self.buffer.append((self.position, raw))
        if len(self.buffer) >= CHUNK:
            self.flush()

    def flush(self) -> None:
        messages = list(self._readable_messages())
        self.buffer = []
        posts: list[Post] = []
        others: list[Message] = []
        for message in messages:
            if card := self._card(message):
                source = self.job.source or guess_source(message.text, message.signature, self.job.formats)
                posts.append(Post(message, card, source))
            else:
                others.append(message)
        self._write_leads(posts)
        self._write_comments(others)

    def _readable_messages(self) -> Iterator[Message]:
        for position, raw in self.buffer:
            try:
                message = read_message(raw)
                # Inside the channel nothing is a copy: a lead that is forwarded there again is a new post.
                yield replace(message, is_copy=message.is_copy and not self.chat.is_channel)
            except UnsupportedMessage:
                self.job.skip("unsupported")
            except BadMessage as error:
                self.job.report.fail(position, "telegram_bad_message", error.column, chat=self.chat.name)

    def _external_id(self, message_id: int) -> str:
        return f"tg:{self.chat.id}:{message_id}"

    def _is_source(self, message: Message) -> bool:
        """Leads come from the channel; in the group these are the copies made by Telegram."""
        return self.chat.is_channel or message.is_copy

    # ---------------------------------------------------------------------------------------------- leads
    def _card(self, message: Message) -> ParsedCard | None:
        """The card in a message, or None when the message is not a lead.

        A post of the channel is a lead when any field was recognised, or when it looks like a card that the
        parser does not understand: then it goes to the "tanilmadi" list. Other messages of the group are
        ordinary talk, except a complete card that somebody typed there. An answer to a message is a comment
        first of all.
        """
        is_source = self._is_source(message)
        if message.blank or (not is_source and (message.reply_to or message.is_forward)):
            return None
        card = parse_card(message.text, self.job.formats)
        if card.state == ParseState.UNRECOGNIZED:
            is_suspect = is_source and not message.reply_to and may_be_card(message.text, self.job.formats)
            return card if is_suspect else None
        card = place_words(card, self.job.dictionaries.courses, self.job.dictionaries.districts)
        is_complete = card.state == ParseState.OK and card.labelled > 1 and bool(card.phones)
        return card if is_complete or (is_source and not message.reply_to) else None

    def _write_leads(self, posts: Sequence[Post]) -> None:
        job = self.job
        drafts = self._drafts(posts)
        written = job.writer.upsert_leads(drafts, refresh=self.is_fresh).outcomes
        snapshots: dict[int, ReactionSnapshot] = {}
        for (message, card, _), draft, outcome in zip(posts, drafts, written, strict=True):
            self.threads[message.id] = draft.external_id
            job.cards[card.state] += 1
            job.leads[outcome] += 1
            if outcome == Outcome.NEW and card.state != ParseState.UNRECOGNIZED:
                job.examine_new(card)
            for reaction in message.reactions:
                if not job.writer.status_of(reaction.emoji):
                    job.unknown_emoji[reaction.emoji or "custom"] += reaction.count
            # A known lead without reactions is compared too: they may have been taken off.
            if message.reactions if outcome == Outcome.NEW else self.is_fresh:
                snapshots[message.id] = self._snapshot(message)
        reacted = dict(zip(snapshots, self._sync(snapshots.values()), strict=True))
        for post, outcome in zip(posts, written, strict=True):
            job.count(reacted.get(post.message.id, outcome) if outcome == Outcome.UNCHANGED else outcome)

    def _snapshot(self, message: Message) -> ReactionSnapshot:
        """The reactions of a post whose lead is known."""
        return ReactionSnapshot(
            lead_external_id=self.threads[message.id],
            message_external_id=self._external_id(message.id),
            reactions=message.reactions,
            seen_at=self.seen_at,
            guessed_at=message.edited_at or message.at,
        )

    def _sync(self, snapshots: Iterable[ReactionSnapshot]) -> list[Outcome]:
        synced = self.job.writer.sync_reactions(list(snapshots))
        self.job.reactions.update(added=synced.added, removed=synced.removed)
        return synced.outcomes

    def _drafts(self, posts: Sequence[Post]) -> list[LeadDraft]:
        known = self.job.writer.lead_ids([self._external_id(post.message.id) for post in posts])
        new = [
            post.message
            for post in posts
            if self._external_id(post.message.id) not in known and self._is_source(post.message)
        ]
        halves = find_halves(new, self._stored_halves(new))
        return [self._draft(post, halves.get(post.message.id)) for post in posts]

    def _stored_halves(self, messages: Sequence[Message]) -> list[StoredHalf]:
        if not messages:
            return []
        first = min(message.at for message in messages) - COPY_DELAY
        last = max(message.at for message in messages) + COPY_DELAY
        if self.chat.is_channel:
            is_half = Lead.external_id == Lead.thread_external_id  # so far only the copy is known
        else:
            is_half = Lead.thread_external_id.is_(None)
        query = (
            select(Lead.external_id, Lead.thread_external_id, Lead.received_at, Lead.raw_text)
            .where(is_half, Lead.received_at.between(first, last), Lead.external_id.startswith("tg:"))
            .order_by(Lead.received_at, Lead.id)
        )
        return [StoredHalf(*row) for row in self.job.db.execute(query)]

    def _draft(self, post: Post, half: StoredHalf | None) -> LeadDraft:
        message = post.message
        external_id = own_id = self._external_id(message.id)
        thread_id, received_at = None, message.at
        if message.is_copy:
            thread_id = own_id
            if half:
                external_id, received_at = half.external_id, half.received_at
        elif half:
            thread_id = half.thread_external_id
        return LeadDraft.from_card(
            post.card,
            external_id=external_id,
            thread_external_id=thread_id,
            received_at=received_at,
            raw_text=message.text,
            source=post.source,
            is_reading=True,
            is_source_guess=self.job.source is None,
        )

    # ------------------------------------------------------------------------------------------- comments
    def _write_comments(self, messages: Sequence[Message]) -> None:
        """Messages that are not leads: answers inside the thread of a lead are comments."""
        job = self.job
        self._find_earlier_threads(messages)
        if self.is_fresh:  # posts of known leads that somebody has edited into something else
            self._sync(self._snapshot(message) for message in messages if message.id in self.threads)
        drafts: list[EventDraft] = []
        for message in messages:
            parent = self._parent(message)
            lead = self.threads.get(parent) if parent is not None else None
            if lead:
                self.threads[message.id] = lead  # also of a picture: somebody may answer it with a text
            elif message.id not in self.threads:
                self.chatter.add(message.id)
            if lead and self._is_answer(message, lead):
                drafts.append(self._comment(message, lead))
            elif message.blank:
                job.skip(message.blank)
            elif self._is_source(message):
                job.skip("not_card")
            else:
                job.skip("chat" if parent is None or parent in self.chatter else "no_lead")
        for outcome in job.writer.upsert_events(drafts, refresh=self.is_fresh).outcomes:
            job.comments[outcome] += 1
            job.count(outcome)

    def _is_answer(self, message: Message, lead: str) -> bool:
        """A voice message or a picture under a lead is work on it like a written comment. Of an album, whose
        pictures come as separate messages, one is enough."""
        person = (lead, message.sender_id)
        before = self.answered.get(person)
        self.answered[person] = message.at
        is_new = before is None or message.at - before > AT_ONCE
        return message.blank is None or (message.blank == "media" and is_new)

    def _parent(self, message: Message) -> int | str | None:
        """What the message answers: a message of this chat, or the external id of one in another chat."""
        if message.reply_to is None or message.is_copy:
            return None
        chat_id, number = message.reply_to
        return number if chat_id in ("", self.chat.id) else f"tg:{chat_id}:{number}"

    def _find_earlier_threads(self, messages: Sequence[Message]) -> None:
        """An export of the last few days holds answers to posts and comments of earlier imports. A post that
        is no card now may have been one before it was edited: its lead goes on, too."""
        own = {message.id for message in messages}
        parents = {parent for message in messages if (parent := self._parent(message)) is not None}
        posts = {m.id for m in messages if self._is_source(m) and not (m.blank or m.reply_to)}
        unknown = {
            parent if isinstance(parent, str) else self._external_id(parent): parent
            for parent in (parents - own | posts) - self.chatter - self.threads.keys()
        }
        for external_id, lead in self.job.writer.leads_behind(unknown.keys()).items():
            self.threads[unknown[external_id]] = lead

    def _comment(self, message: Message, lead: str) -> EventDraft:
        """Anonymous admins and channels have no personal id: their signature or title is kept as it is."""
        return EventDraft(
            external_id=self._external_id(message.id),
            lead_external_id=lead,
            kind=EventKind.COMMENT,
            occurred_at=message.at,
            text=message.text or None,
            actor=message.signature or message.sender,
            actor_id=message.sender_id,
        )
