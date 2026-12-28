"""Storing leads and events: what is recognised as the same row, what is updated, what is kept."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from app.models import ImportBatch, Lead, LeadEvent
from app.models.enums import EventKind, ImportKind, LeadStatus, NameLevel, ParseState, SourceCode
from app.services.app_settings import load_settings
from app.services.dictionaries import load_dictionaries
from app.services.leads_card import parse_card
from app.services.leads_writer import (
    MAX_REACTIONS,
    EventDraft,
    LeadDraft,
    LeadWriter,
    Outcome,
    Reaction,
    ReactionSnapshot,
    Reactor,
)
from app.services.normalize import PhoneValue
from tests.factories import make_course, make_district, make_operator, make_source, phone, tashkent
from tests.leads.cards import SAMPLE_META

NOON = tashkent("2026-12-22", "12:00")
HOUR = timedelta(hours=1)


@pytest.fixture(autouse=True)
def dictionaries(db: Session) -> None:
    for code in SourceCode:
        make_source(db, code)
    make_course(db, "Massaj")
    make_course(db, "Vizaj")
    make_district(db, "Chilonzor")
    make_operator(db, "Aziza", telegram_id=501, telegram_username="aziza_call")
    make_operator(db, "Sardor", telegram_id=502)


def writer(db: Session, batch_id: int | None = None) -> LeadWriter:
    return LeadWriter(db, load_dictionaries(db), load_settings(db), batch_id)


def draft(number: int = 1, **values: Any) -> LeadDraft:
    values.setdefault("external_id", f"tg:1:{number}")
    values.setdefault("received_at", NOON)
    values.setdefault("raw_name", "Karimova Dilnoza")
    values.setdefault("phones", [PhoneValue("00 000 00 01", phone(1))])
    return LeadDraft(**values)


def comment(number: int = 1, **values: Any) -> EventDraft:
    values.setdefault("external_id", f"tg:2:{number}")
    values.setdefault("lead_external_id", "tg:1:1")
    values.setdefault("kind", EventKind.COMMENT)
    values.setdefault("occurred_at", NOON + HOUR)
    values.setdefault("text", "ertaga keladi")
    values.setdefault("actor", "Aziza")
    values.setdefault("actor_id", "user501")
    return EventDraft(**values)


def the_lead(db: Session, external_id: str = "tg:1:1") -> Lead:
    db.expire_all()
    return db.scalars(select(Lead).where(Lead.external_id == external_id)).one()


def the_events(db: Session) -> list[LeadEvent]:
    db.expire_all()
    return list(db.scalars(select(LeadEvent).order_by(LeadEvent.id)))


# --- leads ----------------------------------------------------------------------------------------------


def test_new_lead_is_resolved(db: Session) -> None:
    batch = ImportBatch(kind=ImportKind.TELEGRAM, file_name="kanal.json", sha256="0" * 64)
    db.add(batch)
    db.flush()
    late = datetime(2026, 12, 22, 20, 30, tzinfo=UTC)  # already the 23rd in Tashkent
    text = (
        "Mijoz: Каримова Дилноза Алишер қизи\nTel: 000000001, 00 12 34\n"
        "Yosh: 24\nHudud: chilonzor t\nKurslar: vizaj, massaj"
    )
    lead_draft = LeadDraft.from_card(
        parse_card(text), external_id="tg:1:1", received_at=late, raw_text=text, source=SourceCode.SITE
    )
    saver = writer(db, batch.id)
    assert saver.upsert_leads([lead_draft]).outcomes == [Outcome.NEW]

    lead = the_lead(db)
    assert saver.touched == {lead.id}
    assert (lead.received_at, lead.received_day) == (late, date(2026, 12, 23))
    assert (lead.raw_name, lead.full_name) == (
        "Каримова Дилноза Алишер қизи",
        "Karimova Dilnoza Alisher qizi",
    )
    assert (lead.last_name, lead.first_name, lead.middle_name) == ("Karimova", "Dilnoza", "Alisher qizi")
    assert (lead.name_level, lead.name_key != "") == (NameLevel.FULL, True)
    assert (lead.age, lead.raw_district, lead.raw_course) == (24, "chilonzor t", "vizaj, massaj")
    assert lead.district is not None
    assert lead.district.name == "Chilonzor"
    assert lead.course is not None
    assert lead.course.name == "Vizaj"
    assert lead.extra_course_ids == [make_id(db, "Massaj")]
    assert (lead.source.code, lead.parse_state, lead.parse_format) == (
        SourceCode.SITE,
        ParseState.OK,
        "labelled",
    )
    assert (lead.raw_text, lead.import_batch_id) == (text, batch.id)
    assert [(p.position, p.e164, p.raw, p.is_primary, p.is_valid) for p in lead.phones] == [
        (0, phone(1), "000000001", True, True),
        (1, None, "00 12 34", False, False),
    ]


def make_id(db: Session, course: str) -> int:
    match = load_dictionaries(db).courses.find(course)
    assert match is not None
    return match


def test_primary_phone_is_the_first_valid_one(db: Session) -> None:
    broken, good, spare = PhoneValue("00 12", None), PhoneValue("a", phone(1)), PhoneValue("b", phone(2))
    writer(db).upsert_leads([draft(1, phones=[broken, good, spare]), draft(2, phones=[broken])])
    assert [(p.raw, p.is_primary) for p in the_lead(db).phones] == [
        ("00 12", False),
        ("a", True),
        ("b", False),
    ]
    assert [(p.raw, p.is_primary) for p in the_lead(db, "tg:1:2").phones] == [("00 12", True)]


def test_same_data_twice_changes_nothing(db: Session) -> None:
    drafts = [draft(1), draft(2, raw_course="noma'lum kurs", age=20), draft(3, raw_name="", phones=[])]
    writer(db).upsert_leads(drafts)
    before = the_lead(db).updated_at
    again = writer(db)
    result = again.upsert_leads(drafts)
    assert (result.count(Outcome.UNCHANGED), again.touched) == (3, set())
    assert the_lead(db).updated_at == before


@pytest.mark.parametrize(
    ("change", "column", "value"),
    [
        ({"raw_name": "Karimova Dilnoza Alisher qizi"}, "name_level", NameLevel.FULL),
        ({"age": 25}, "age", 25),
        ({"raw_course": "massaj"}, "raw_course", "massaj"),
        ({"raw_text": "yangi matn"}, "raw_text", "yangi matn"),
        ({"parse_state": ParseState.PARTIAL}, "parse_state", ParseState.PARTIAL),
        ({"received_at": NOON + timedelta(days=1)}, "received_day", date(2026, 12, 23)),
    ],
)
def test_edited_card_updates_the_lead(db: Session, change: Any, column: str, value: Any) -> None:
    writer(db).upsert_leads([draft()])
    lead_id = the_lead(db).id
    second = writer(db)
    assert second.upsert_leads([draft(**change)]).outcomes == [Outcome.UPDATED]
    assert second.touched == {lead_id}
    assert getattr(the_lead(db), column) == value
    assert [p.e164 for p in the_lead(db).phones] == [phone(1)]


def test_changed_phones_replace_the_old_ones(db: Session) -> None:
    writer(db).upsert_leads([draft()])
    second = writer(db)
    result = second.upsert_leads([draft(phones=[PhoneValue("b", phone(2)), PhoneValue("a", phone(1))])])
    lead = the_lead(db)
    assert (result.outcomes, second.touched) == ([Outcome.UPDATED], {lead.id})
    assert [(p.e164, p.is_primary) for p in lead.phones] == [(phone(2), True), (phone(1), False)]


def test_new_alias_is_applied_by_the_next_import(db: Session) -> None:
    writer(db).upsert_leads([draft(raw_course="uqalash")])
    assert the_lead(db).course_id is None
    make_course(db, "Davolash", aliases=["uqalash"])
    assert writer(db).upsert_leads([draft(raw_course="uqalash")]).outcomes == [Outcome.UPDATED]
    assert the_lead(db).course_id == make_id(db, "Davolash")


def test_texts_that_the_database_cuts_are_still_unchanged(db: Session) -> None:
    long = draft(
        raw_name="Dilnoza " * 40,
        raw_text="Ism:\x00 Dilnoza",
        raw_course="k" * 300,
        phones=[PhoneValue("0" * 200, None)],
    )
    writer(db).upsert_leads([long])
    lead = the_lead(db)
    assert (lead.raw_text, len(lead.raw_name), len(lead.phones[0].raw)) == ("Ism: Dilnoza", 255, 120)
    assert writer(db).upsert_leads([long]).outcomes == [Outcome.UNCHANGED]


def test_last_draft_of_a_repeated_id_counts(db: Session) -> None:
    result = writer(db).upsert_leads([draft(age=20), draft(2), draft(age=21)])
    assert result.outcomes == [Outcome.UNCHANGED, Outcome.NEW, Outcome.NEW]
    assert the_lead(db).age == 21


# --- a post and its copy in the discussion group --------------------------------------------------------

COPY = draft(external_id="tg:2:10", thread_external_id="tg:2:10", received_at=NOON + timedelta(seconds=2))


def test_copy_first_then_the_post(db: Session) -> None:
    writer(db).upsert_leads([COPY])
    lead_id = the_lead(db, "tg:2:10").id
    post = draft(thread_external_id="tg:2:10")
    assert writer(db).upsert_leads([post]).outcomes == [Outcome.UPDATED]
    lead = the_lead(db)
    assert (lead.id, lead.thread_external_id, lead.received_at) == (lead_id, "tg:2:10", NOON)


def test_known_copy_does_not_touch_what_the_post_has_told(db: Session) -> None:
    writer(db).upsert_leads([draft(thread_external_id="tg:2:10", source=SourceCode.INSTAGRAM_BOT)])
    assert writer(db).upsert_leads([COPY]).outcomes == [Outcome.UNCHANGED]
    lead = the_lead(db)
    assert (lead.received_at, lead.source.code) == (NOON, SourceCode.INSTAGRAM_BOT)
    # The channel export does not know the copy, but the link stays.
    assert writer(db).upsert_leads([draft()]).outcomes == [Outcome.UNCHANGED]
    assert the_lead(db).thread_external_id == "tg:2:10"


def test_older_data_only_fills_gaps(db: Session) -> None:
    writer(db).upsert_leads([COPY])
    old_post = draft(thread_external_id="tg:2:10", raw_name="Eski ism", phones=[], age=99)
    result = writer(db).upsert_leads([old_post, draft(2)], refresh=False)
    assert result.outcomes == [Outcome.UPDATED, Outcome.NEW]
    lead = the_lead(db)
    assert (lead.received_at, lead.raw_name, lead.age) == (NOON, "Karimova Dilnoza", None)
    assert [p.e164 for p in lead.phones] == [phone(1)]
    assert writer(db).upsert_leads([old_post], refresh=False).outcomes == [Outcome.UNCHANGED]


@pytest.mark.parametrize(
    ("known", "draft_values", "source"),
    [
        (
            SourceCode.INSTAGRAM_BOT,
            {"source": SourceCode.META_FORM, "is_source_guess": True},
            "instagram_bot",
        ),
        (SourceCode.OTHER, {"source": SourceCode.META_FORM, "is_source_guess": True}, "meta_form"),
        (SourceCode.INSTAGRAM_BOT, {"source": SourceCode.SITE}, "site"),  # somebody has said so
        (SourceCode.INSTAGRAM_BOT, {"source": SourceCode.OTHER}, "instagram_bot"),
    ],
)
def test_guess_replaces_only_an_unknown_source(
    db: Session, known: SourceCode, draft_values: dict[str, Any], source: str
) -> None:
    writer(db).upsert_leads([draft(source=known)])
    writer(db).upsert_leads([draft(**draft_values)])
    assert the_lead(db).source.code == source


# --- comments -------------------------------------------------------------------------------------------


def test_comments(db: Session) -> None:
    writer(db).upsert_leads([draft(thread_external_id="tg:2:10"), draft(2)])
    first = writer(db)
    result = first.upsert_events(
        [
            comment(1, lead_external_id="tg:2:10"),
            comment(2, lead_external_id="tg:1:404"),
            comment(3, actor="@Aziza_call", actor_id=None),
            comment(4, actor="sardor", actor_id="user999"),
            comment(5, actor="TA lidlar", actor_id="channel1"),
            comment(6, actor=None, actor_id="501"),
        ]
    )
    assert result.outcomes == [Outcome.NEW, Outcome.NO_LEAD, *[Outcome.NEW] * 4]
    assert first.touched == {the_lead(db).id}
    aziza, sardor = (load_dictionaries(db).operators.find(telegram_id=i) for i in (501, 502))
    assert [(e.operator_id, e.raw_actor, e.raw_actor_id) for e in the_events(db)] == [
        (aziza, "Aziza", "501"),
        (aziza, "@Aziza_call", None),
        (sardor, "sardor", "999"),
        (None, "TA lidlar", "channel1"),
        (aziza, None, "501"),
    ]
    saved = the_events(db)[0]
    assert (saved.kind, saved.text, saved.occurred_at) == (EventKind.COMMENT, "ertaga keladi", NOON + HOUR)
    assert (saved.occurred_day, saved.time_estimated, saved.operator_inferred) == (
        date(2026, 12, 22),
        False,
        False,
    )


def test_comment_again_edited_and_moved(db: Session) -> None:
    writer(db).upsert_leads([draft(1), draft(2)])
    writer(db).upsert_events([comment()])
    again = writer(db)
    assert again.upsert_events([comment()]).outcomes == [Outcome.UNCHANGED]
    assert again.touched == set()

    edited = comment(text="ko'tarmadi")
    assert writer(db).upsert_events([edited], refresh=False).outcomes == [Outcome.UNCHANGED]
    assert writer(db).upsert_events([comment(), edited]).outcomes == [Outcome.UNCHANGED, Outcome.UPDATED]
    assert [e.text for e in the_events(db)] == ["ko'tarmadi"]

    moved = writer(db)
    moved.upsert_events([replace(edited, lead_external_id="tg:1:2")])
    assert moved.touched == {the_lead(db).id, the_lead(db, "tg:1:2").id}  # both must be recomputed


def test_operator_registered_later_is_found_by_the_next_import(db: Session) -> None:
    writer(db).upsert_leads([draft()])
    unknown = comment(actor="Yangi xodim", actor_id="user700")
    writer(db).upsert_events([unknown])
    assert the_events(db)[0].operator_id is None
    operator = make_operator(db, "Yangi", telegram_id=700)
    assert writer(db).upsert_events([unknown]).outcomes == [Outcome.UPDATED]
    assert the_events(db)[0].operator_id == operator.id


# --- reactions ------------------------------------------------------------------------------------------

AZIZA, SARDOR = ("Aziza", "user501"), ("Sardor", "user502")


def by(person: tuple[str, str], hours: float | None = 1) -> Reactor:
    return Reactor(*person, at=None if hours is None else NOON + timedelta(hours=hours))


def react(db: Session, *reactions: Reaction, seen: float = 24, guess: float = 2) -> Any:
    """One snapshot of the lead's copy in the group."""
    if db.scalar(select(func.count(Lead.id))) == 0:
        writer(db).upsert_leads([draft()])
    saver = writer(db)
    result = saver.sync_reactions(
        [
            ReactionSnapshot(
                lead_external_id="tg:1:1",
                message_external_id="tg:2:10",
                reactions=reactions,
                seen_at=NOON + timedelta(hours=seen),
                guessed_at=NOON + timedelta(hours=guess),
            )
        ]
    )
    is_changed = result.outcomes == [Outcome.UPDATED]
    assert is_changed == bool(saver.touched)
    return result.added, result.removed, is_changed


def history(db: Session) -> list[tuple[str, float, float | None]]:
    """External id without the message, hours after the lead, hours until the removal."""
    return [
        (
            e.external_id.removeprefix("tg:2:10:r:"),
            (e.occurred_at - NOON) / HOUR,
            (e.removed_at - NOON) / HOUR if e.removed_at else None,
        )
        for e in the_events(db)
    ]


def test_reaction_with_name_and_time(db: Session) -> None:
    assert react(db, Reaction("👍", 1, (by(AZIZA),))) == (1, 0, True)
    saved = the_events(db)[0]
    assert saved.external_id == "tg:2:10:r:👍:501"
    assert (saved.kind, saved.emoji, saved.status_code) == (EventKind.REACTION, "👍", LeadStatus.KELADI)
    assert (saved.occurred_at, saved.time_estimated) == (NOON + HOUR, False)
    assert (saved.operator is not None and saved.operator.display_name, saved.raw_actor) == ("Aziza", "Aziza")
    assert react(db, Reaction("👍", 1, (by(AZIZA),))) == (0, 0, False)


@pytest.mark.parametrize(
    ("emoji", "stored_id", "status"),
    [
        ("🆒", "🆒:501", LeadStatus.KOTARMADI),
        ("💔\ufe0f", "💔:501", LeadStatus.RAQAM_YOQ),
        ("👍🏽", "👍:501", LeadStatus.KELADI),
        ("🔥", "🔥:501", None),
        (None, "custom:501", None),
    ],
)
def test_meaning_of_emoji(db: Session, emoji: str | None, stored_id: str, status: LeadStatus | None) -> None:
    react(db, Reaction(emoji, 1, (by(AZIZA),)))
    saved = the_events(db)[0]
    assert (saved.external_id, saved.emoji, saved.status_code) == (f"tg:2:10:r:{stored_id}", emoji, status)


def test_reaction_changes_disappears_and_comes_back(db: Session) -> None:
    react(db, Reaction("🆒", 1, (by(AZIZA, 1),)), seen=2)
    assert react(db, Reaction("👍", 1, (by(AZIZA, 5),)), seen=6) == (1, 1, True)
    assert history(db) == [("🆒:501", 1, 6), ("👍:501", 5, None)]
    assert react(db, seen=8) == (0, 1, True)
    assert react(db, seen=9) == (0, 0, False)
    assert history(db) == [("🆒:501", 1, 6), ("👍:501", 5, 8)]
    # The very same reaction is there again: the earlier snapshot was incomplete.
    assert react(db, Reaction("👍", 1, (by(AZIZA, 5),)), seen=10) == (0, 0, True)
    assert history(db) == [("🆒:501", 1, 6), ("👍:501", 5, None)]


def test_reaction_set_again_keeps_the_first_time(db: Session) -> None:
    react(db, Reaction("🆒", 1, (by(AZIZA, 1),)), seen=2)
    assert react(db, Reaction("🆒", 1, (by(AZIZA, 30),)), seen=31) == (1, 0, True)
    first = int((NOON + HOUR).timestamp())
    assert history(db) == [(f"🆒:501@{first}", 1, 30), ("🆒:501", 30, None)]
    assert react(db, Reaction("🆒", 1, (by(AZIZA, 30),)), seen=32) == (0, 0, False)


def event_of(emoji: str, hours: float, person: tuple[str, str] = AZIZA) -> EventDraft:
    """The same reaction as a bot tells it, at once and with its exact time."""
    return comment(
        external_id=f"tg:2:10:r:{emoji}:{person[1].removeprefix('user')}",
        kind=EventKind.REACTION,
        occurred_at=NOON + timedelta(hours=hours),
        emoji=emoji,
        text=None,
        actor=person[0],
        actor_id=person[1],
    )


def tell(db: Session, *events: EventDraft) -> list[Outcome]:
    if db.scalar(select(func.count(Lead.id))) == 0:
        writer(db).upsert_leads([draft()])
    return writer(db).upsert_events(events).outcomes


def test_export_says_nothing_about_later_reactions(db: Session) -> None:
    """The bot has reported them after the last message of the export, which is uploaded only now."""
    tell(db, event_of("🆒", 1), event_of("👍", 5))
    assert react(db, Reaction("🆒", 1, (by(AZIZA, 1),)), seen=3) == (0, 0, False)
    assert history(db) == [("🆒:501", 1, None), ("👍:501", 5, None)]
    # Two people had chosen 🆒 by then. The later one of Sardor cannot be the nameless second one.
    tell(db, event_of("🆒", 6, SARDOR))
    react(db, Reaction("🆒", 2, (by(AZIZA, 1),)), seen=3)
    assert history(db)[2:] == [("🆒:502", 6, None), ("🆒:#1", 2, None)]
    assert react(db, seen=7) == (0, 4, True)  # an export of the evening shows that all of them are gone


def test_export_knows_only_the_first_time_of_a_reaction_that_was_set_again(db: Session) -> None:
    first = int((NOON + HOUR).timestamp())
    tell(db, event_of("🆒", 30))
    assert react(db, Reaction("🆒", 1, (by(AZIZA, 1),)), seen=3) == (1, 0, True)
    assert history(db) == [("🆒:501", 30, None), (f"🆒:501@{first}", 1, 30)]
    assert react(db, Reaction("🆒", 1, (by(AZIZA, 1),)), seen=3) == (0, 0, False)


@pytest.mark.parametrize("hours", [1, 1.01])
def test_repeated_event_does_not_bring_a_reaction_back(db: Session, hours: float) -> None:
    """A bot repeats what it has told already when no answer has come. That is no news of the reaction."""
    tell(db, event_of("👍", 1))
    react(db, seen=8)
    assert tell(db, event_of("👍", hours)) == [Outcome.UNCHANGED]
    assert history(db) == [("👍:501", 1, 8)]


def test_event_that_is_late_was_over_when_the_export_was_made(db: Session) -> None:
    first, last = (int((NOON + hours * HOUR).timestamp()) for hours in (1, 5))
    tell(db, event_of("👍", 1))
    react(db, seen=8)
    assert tell(db, event_of("👍", 5)) == [Outcome.NEW]
    assert history(db) == [(f"👍:501@{first}", 1, 5), ("👍:501", 5, 8)]
    assert tell(db, event_of("👍", 9)) == [Outcome.NEW]  # but this one is news
    assert history(db) == [(f"👍:501@{first}", 1, 5), (f"👍:501@{last}", 5, 8), ("👍:501", 9, None)]


@pytest.mark.parametrize("order", [(1, 30, 50), (50, 30, 1), (30, 50, 1), (30, 1, 50)])
def test_times_of_a_reaction_in_any_order(db: Session, order: tuple[int, ...]) -> None:
    """The result is that of three exports, one after every call."""
    writer(db).upsert_leads([draft()])
    for hours in sorted(order):
        react(db, Reaction("🆒", 1, (by(AZIZA, hours),)), seen=hours)
    expected = sorted(history(db))
    assert [removed for _, _, removed in expected] == [None, 30, 50]
    db.query(LeadEvent).delete()

    assert tell(db, *(event_of("🆒", hours) for hours in order)) == [Outcome.NEW] * 3
    assert sorted(history(db)) == expected
    db.query(LeadEvent).delete()
    for hours in order:
        assert tell(db, event_of("🆒", hours)) == [Outcome.NEW]
    assert sorted(history(db)) == expected
    assert tell(db, *(event_of("🆒", hours) for hours in order)) == [Outcome.UNCHANGED] * 3


def test_two_clocks_tell_of_one_reaction(db: Session) -> None:
    """A bot may look at its own clock. The time of Telegram, which is in the export, stays."""
    tell(db, event_of("🆒", 1.01))
    assert react(db, Reaction("🆒", 1, (by(AZIZA, 1),))) == (0, 0, True)
    assert history(db) == [("🆒:501", 1, None)]
    assert tell(db, event_of("🆒", 1.01)) == [Outcome.UNCHANGED]


def test_exact_time_of_a_nameless_reaction_is_not_moved(db: Session) -> None:
    """A guess in the first minute takes over the time of the comment, a fact does not."""
    fast = replace(event_of("👍", 0.01), actor=None, actor_id=None, external_id="x:1")
    tell(db, fast, comment(occurred_at=NOON + 3 * HOUR))
    for _ in range(2):
        saver = writer(db)
        saver.upsert_events([fast])
        saver.touched.add(the_lead(db).id)
        saver.infer_operators()
        reaction_, _ = the_events(db)
        assert (reaction_.occurred_at, reaction_.operator_inferred) == (NOON + 0.01 * HOUR, True)


def test_known_person_is_not_forgotten(db: Session) -> None:
    """An export has told the id of somebody whose @username the panel does not know."""
    writer(db).upsert_leads([draft()])
    writer(db).upsert_events([comment(actor="Aziza", actor_id="user501")])
    assert writer(db).upsert_events([comment(actor="@boshqa_nom", actor_id=None)]).outcomes == [
        Outcome.UNCHANGED
    ]
    [saved] = the_events(db)
    assert (saved.operator and saved.operator.display_name, saved.raw_actor_id) == ("Aziza", "501")


def test_reactions_without_names(db: Session) -> None:
    assert react(db, Reaction("👍", 2), Reaction("🆒", 1), guess=3) == (3, 0, True)
    assert history(db) == [("👍:#1", 3, None), ("👍:#2", 3, None), ("🆒:#1", 3, None)]
    assert all(e.time_estimated and e.operator_id is None and e.raw_actor is None for e in the_events(db))
    # A later guess about the time does not replace the first one.
    assert react(db, Reaction("👍", 1), Reaction("🆒", 1), guess=9, seen=10) == (0, 1, True)
    assert history(db) == [("👍:#1", 3, None), ("👍:#2", 3, 10), ("🆒:#1", 3, None)]


def test_only_the_latest_people_are_named(db: Session) -> None:
    react(db, Reaction("👍", 3, (by(SARDOR, 2), by(AZIZA, 1))))
    assert history(db) == [("👍:502", 2, None), ("👍:501", 1, None), ("👍:#1", 2, None)]
    # Three newer names: those known before are still counted, the nameless one is among the new people.
    newer = tuple(by((f"Xodim {i}", f"user60{i}"), 10 + i) for i in (3, 2, 1))
    assert react(db, Reaction("👍", 5, newer), seen=20) == (3, 0, True)
    assert history(db)[:2] == [("👍:502", 2, None), ("👍:501", 1, None)]
    assert [row[0] for row in history(db)[2:]] == ["👍:603", "👍:602", "👍:601"]
    # Four are left, three of them named: the oldest known one is the one who left.
    assert react(db, Reaction("👍", 4, newer), seen=30) == (0, 1, True)
    assert history(db)[:2] == [("👍:502", 2, None), ("👍:501", 1, 30)]


def test_nameless_reaction_gets_a_name_later(db: Session) -> None:
    react(db, Reaction("👍", 1), guess=3)
    assert react(db, Reaction("👍", 1, (by(AZIZA),))) == (1, 0, True)
    assert history(db) == [("👍:501", 1, None)]


def test_absurd_counter_is_limited(db: Session) -> None:
    assert react(db, Reaction("👍", 10**9))[0] == MAX_REACTIONS


def test_snapshot_of_an_unknown_lead(db: Session) -> None:
    snapshot = ReactionSnapshot("tg:1:404", "tg:2:404", (Reaction("👍", 1),), NOON, NOON)
    assert writer(db).sync_reactions([snapshot]).outcomes == [Outcome.NO_LEAD]


def on_the_post(*reactions: Reaction) -> list[ReactionSnapshot]:
    """The other half of the same lead: channels never tell who reacted."""
    return [ReactionSnapshot("tg:1:1", "tg:1:1", reactions, NOON + 24 * HOUR, NOON + 2 * HOUR)]


@pytest.mark.parametrize("post_first", [True, False])
def test_reaction_seen_on_the_post_and_on_its_copy_counts_once(db: Session, post_first: bool) -> None:
    post = on_the_post(Reaction("👍", 1), Reaction("🤔", 1))
    writer(db).upsert_leads([draft()])
    if post_first:
        assert writer(db).sync_reactions(post).added == 2
    react(db, Reaction("👍", 1, (by(AZIZA),)), Reaction("🆒", 1, (by(AZIZA, 0.5),)))
    assert writer(db).sync_reactions(post).outcomes == [Outcome.UNCHANGED if post_first else Outcome.UPDATED]
    assert {e.external_id: e.removed_at for e in the_events(db)} == {
        "tg:1:1:r:🤔:#1": None,
        "tg:2:10:r:👍:501": None,
        "tg:2:10:r:🆒:501": None,
    }
    # When the person takes it off, the post is the only one that still shows it.
    react(db, Reaction("🆒", 1, (by(AZIZA, 0.5),)))
    assert writer(db).sync_reactions(post).added == 1


# --- who set a nameless reaction ------------------------------------------------------------------------


def guess_operator(db: Session, *comments: tuple[str, float], reaction_at: float) -> tuple[Any, ...]:
    react(db, Reaction("👍", 1), guess=reaction_at)
    saver = writer(db)
    saver.upsert_events(
        [
            comment(i, actor_id=actor_id, actor=None, occurred_at=NOON + timedelta(hours=hours))
            for i, (actor_id, hours) in enumerate(comments, 1)
        ]
    )
    saver.touched.add(the_lead(db).id)
    saver.infer_operators()
    found = next(e for e in the_events(db) if e.kind == EventKind.REACTION)
    name = found.operator.display_name if found.operator else None
    return name, found.operator_inferred, (found.occurred_at - NOON) / HOUR


@pytest.mark.parametrize(
    ("comments", "reaction_at", "expected"),
    [
        # A moment later than the post is known: the nearest comment gives only the operator.
        ([("user501", 1), ("user502", 30)], 28, ("Sardor", True, 28)),
        ([("user501", 1), ("user502", 30)], 2, ("Aziza", True, 2)),
        # Only the time of the post is known: the comment also tells when the call was made.
        ([("user501", 1), ("user502", 30)], 0, ("Aziza", True, 1)),
        # Nobody guesses a person who is not a registered operator.
        ([("user900", 1), ("user502", 30)], 0, (None, False, 1)),
        ([], 0, (None, False, 0)),
        ([], 5, (None, False, 5)),
    ],
)
def test_operator_of_a_nameless_reaction(
    db: Session, comments: list[tuple[str, float]], reaction_at: float, expected: tuple[Any, ...]
) -> None:
    assert guess_operator(db, *comments, reaction_at=reaction_at) == expected
    # The same export once more: the guess is stable and nothing is reported as changed.
    assert react(db, Reaction("👍", 1), guess=reaction_at) == (0, 0, False)


# --- lookups and volume ---------------------------------------------------------------------------------


def test_lead_behind_a_post_a_copy_or_a_comment(db: Session) -> None:
    saver = writer(db)
    saver.upsert_leads([draft(thread_external_id="tg:2:10")])
    saver.upsert_events([comment(11)])
    wanted = ["tg:1:1", "tg:2:10", "tg:2:11", "tg:2:12"]
    assert saver.leads_behind(wanted) == {"tg:1:1": "tg:1:1", "tg:2:10": "tg:1:1", "tg:2:11": "tg:1:1"}


@contextmanager
def statements(db: Session) -> Iterator[list[str]]:
    seen: list[str] = []

    def remember(_c: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        seen.append(statement)

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", remember)
    yield seen
    event.remove(engine, "before_cursor_execute", remember)


def test_number_of_statements_does_not_grow_with_the_rows(db: Session) -> None:
    def write(first: int, amount: int) -> int:
        numbers = range(first, first + amount)
        saver = writer(db)
        with statements(db) as seen:
            saver.upsert_leads([draft(i, age=i % 50 if i % 2 else None) for i in numbers])
            saver.upsert_events([comment(i, lead_external_id=f"tg:1:{i}") for i in numbers])
            saver.sync_reactions(
                [
                    ReactionSnapshot(f"tg:1:{i}", f"tg:1:{i}", (Reaction("👍", 1),), NOON + HOUR, NOON)
                    for i in numbers
                ]
            )
            saver.infer_operators()
        return len(seen)

    assert write(1, 5) == write(1000, 500) <= 16


def test_card_text_of_the_sample(db: Session) -> None:
    card = parse_card(SAMPLE_META)
    writer(db).upsert_leads(
        [LeadDraft.from_card(card, external_id="tg:1:1", received_at=NOON, raw_text=SAMPLE_META)]
    )
    lead = the_lead(db)
    assert (lead.full_name, lead.age, lead.parse_format, lead.source.code) == (
        "Karimova Dilnoza",
        24,
        "meta_forma",
        SourceCode.OTHER,
    )
