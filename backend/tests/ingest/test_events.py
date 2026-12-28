"""POST /api/ingest/lead-events: reactions and comments, and what they change in their lead."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Lead, LeadEvent
from app.models.enums import EventKind, LeadStatus
from tests.factories import make_event, make_lead, make_operator, tashkent
from tests.ingest.conftest import EVENT, LEAD, Bot, counts, problems

COMMENT = EVENT | {
    "external_id": "tg:guruh:67891",
    "occurred_at": "2026-12-22T04:41:00Z",
    "kind": "comment",
    "emoji": None,
    "text": "ertaga keladi",
}


@pytest.fixture(autouse=True)
def known_lead(bot: Bot) -> None:
    assert counts(bot.leads(LEAD)) == (1, 0, 0)


def lead(db: Session, external_id: str = LEAD["external_id"]) -> Lead:
    db.expire_all()
    return db.scalars(select(Lead).where(Lead.external_id == external_id)).one()


def operator_of(db: Session, external_id: str) -> str | None:
    db.expire_all()
    event = db.scalars(select(LeadEvent).where(LeadEvent.external_id == external_id)).one()
    return event.operator.display_name if event.operator else None


# --- What is stored ---------------------------------------------------------------------------------------


def test_the_body_of_appendix_d(bot: Bot, db: Session) -> None:
    response = bot.events(EVENT)
    assert (response.status_code, response.json()) == (
        200,
        {"accepted": 1, "repeated": 0, "failed": 0, "errors": []},
    )
    stored = lead(db)
    [event] = stored.events
    assert (event.external_id, event.kind, event.emoji) == ("tg:guruh:67890", EventKind.REACTION, "👍")
    assert event.occurred_at == datetime(2026, 12, 22, 4, 40, tzinfo=UTC)
    assert (event.text, event.raw_actor, event.time_estimated) == (None, "@operator_username", False)
    assert event.operator
    assert event.operator.display_name == "Aziza"
    # the lead has followed at once
    assert (stored.current_status, stored.events_count, stored.comments_count) == (LeadStatus.KELADI, 1, 0)
    assert (stored.first_response_sec, stored.responder_id) == (25 * 60, event.operator_id)


def test_comment(bot: Bot, db: Session) -> None:
    assert counts(bot.events(EVENT, COMMENT)) == (2, 0, 0)
    stored = lead(db)
    assert [(e.kind, e.text, e.status_code) for e in stored.events] == [
        (EventKind.REACTION, None, LeadStatus.KELADI),
        (EventKind.COMMENT, "ertaga keladi", None),
    ]
    assert (stored.current_status, stored.events_count, stored.comments_count) == (LeadStatus.KELADI, 2, 1)


def test_reaction_that_is_not_in_the_table_gives_no_status(bot: Bot, db: Session) -> None:
    assert counts(bot.events(EVENT | {"emoji": "🔥"})) == (1, 0, 0)
    stored = lead(db)
    assert (stored.events[0].emoji, stored.current_status, stored.events_count) == ("🔥", None, 1)


@pytest.mark.parametrize("emoji", ["👍", "👍🏽", "❤️", "❤", "🆒", "👨‍💻"])
def test_every_way_of_writing_an_emoji(bot: Bot, db: Session, emoji: str) -> None:
    assert counts(bot.events(EVENT | {"emoji": emoji})) == (1, 0, 0)
    assert lead(db).events[0].emoji == emoji


@pytest.mark.parametrize(
    ("actor", "operator"),
    [
        ("@Operator_Username", "Aziza"),
        ("7000000002", "Sardor"),  # many people have no username
        ("user7000000002", "Sardor"),  # as exports write it
        ("sardor", "Sardor"),
        ("@boshqa", None),
        ("9999999999999999999999999", None),
        (None, None),
        (" ", None),
    ],
)
def test_who_did_it(bot: Bot, db: Session, actor: str | None, operator: str | None) -> None:
    assert counts(bot.events(EVENT | {"actor": actor})) == (1, 0, 0)
    assert operator_of(db, EVENT["external_id"]) == operator
    assert lead(db).events[0].raw_actor == ((actor or "").strip() or None)


def test_nameless_reaction_belongs_to_the_author_of_the_nearest_comment(bot: Bot, db: Session) -> None:
    """The same rule as in the imports (QARORLAR 8), also when the comment comes later."""
    assert counts(bot.events(EVENT | {"actor": None})) == (1, 0, 0)
    assert operator_of(db, EVENT["external_id"]) is None
    assert counts(bot.events(COMMENT | {"actor": "7000000002"})) == (1, 0, 0)
    assert operator_of(db, EVENT["external_id"]) == "Sardor"
    assert counts(bot.events(EVENT | {"actor": None})) == (0, 1, 0)


def test_chat_id_as_bots_see_it(bot: Bot, db: Session) -> None:
    bot.leads(LEAD | {"external_id": "tg:1000000001:11"})
    event = EVENT | {
        "external_id": "tg:-1001000000002:101:r:👍:7000000001",
        "lead_external_id": "tg:-1001000000001:11",
    }
    assert counts(bot.events(event)) == (1, 0, 0)
    [stored] = lead(db, "tg:1000000001:11").events
    assert stored.external_id == "tg:1000000002:101:r:👍:7000000001"


def test_operators_who_do_not_count(bot: Bot, db: Session) -> None:
    make_operator(db, "Yordamchi bot", telegram_username="yordamchi", counts_in_reports=False)
    db.commit()
    assert counts(bot.events(EVENT | {"actor": "@yordamchi"})) == (1, 0, 0)
    assert (lead(db).current_status, lead(db).events_count) == (None, 0)


# --- Sent again -------------------------------------------------------------------------------------------


def test_repeated_events(bot: Bot, db: Session) -> None:
    assert counts(bot.events(EVENT, COMMENT)) == (2, 0, 0)
    before = lead(db).updated_at
    assert counts(bot.events(COMMENT, EVENT)) == (0, 2, 0)
    assert (lead(db).events_count, lead(db).updated_at) == (2, before)


def test_edited_comment(bot: Bot, db: Session) -> None:
    bot.events(COMMENT)
    assert counts(bot.events(COMMENT | {"text": "indinga keladi"})) == (1, 0, 0)
    assert [event.text for event in lead(db).events] == ["indinga keladi"]


FIRST_CALL = EVENT | {"emoji": "🆒"}
SECOND_CALL = FIRST_CALL | {"occurred_at": "2026-12-22T08:00:00Z"}


@pytest.mark.parametrize(
    "requests",
    [
        [[FIRST_CALL], [SECOND_CALL]],
        [[SECOND_CALL], [FIRST_CALL]],  # the first one had to wait in the queue of the bot
        [[FIRST_CALL, SECOND_CALL]],
        [[SECOND_CALL, FIRST_CALL]],
    ],
)
def test_reaction_that_is_set_again(bot: Bot, db: Session, requests: list[list[dict[str, Any]]]) -> None:
    """Taken off and set again after another call. The answer time of the lead is still that of the first."""
    for request in requests:
        assert counts(bot.events(*request)) == (len(request), 0, 0)
    stored = lead(db)
    assert [event.occurred_at.hour for event in stored.events] == [4, 8]
    assert stored.events[1].external_id == EVENT["external_id"]
    assert (stored.first_response_sec, stored.events_count) == (25 * 60, 2)
    assert (stored.current_status, stored.current_status_at) == (
        LeadStatus.KOTARMADI,
        datetime(2026, 12, 22, 8, 0, tzinfo=UTC),
    )
    assert counts(bot.events(FIRST_CALL, SECOND_CALL)) == (0, 2, 0)
    # Within a minute it is the same reaction, told by another clock.
    assert counts(bot.events(SECOND_CALL | {"occurred_at": "2026-12-22T08:00:20.700Z"})) == (0, 1, 0)
    assert lead(db).events_count == 2


def test_reaction_that_is_gone_does_not_come_back(bot: Bot, db: Session) -> None:
    """An export has shown that it was taken off. A bot may send its queue once more at any time."""
    bot.events(EVENT)
    event = db.scalars(select(LeadEvent)).one()
    event.removed_at = datetime(2026, 12, 22, 7, 0, tzinfo=UTC)
    db.commit()
    assert counts(bot.events(EVENT)) == (0, 1, 0)
    assert lead(db).events[0].removed_at == datetime(2026, 12, 22, 7, 0, tzinfo=UTC)
    # Set again after that: this is news.
    assert counts(bot.events(EVENT | {"occurred_at": "2026-12-22T08:00:00Z"})) == (1, 0, 0)
    assert (lead(db).current_status, lead(db).events_count) == (LeadStatus.KELADI, 2)


@pytest.mark.parametrize("emoji", ["❤️", "❤", "❤\ufe0e"])
@pytest.mark.parametrize("person", ["7000000001", "user7000000001"])
def test_spelling_of_a_reaction_id(bot: Bot, db: Session, emoji: str, person: str) -> None:
    """The library of the bot may write an emoji or a person otherwise than an export does. The person in the
    id is known although the bot tells only a @username that the panel has never heard of."""
    reaction = EVENT | {"emoji": emoji, "external_id": f"tg:-1002:9:r:{emoji}:{person}", "actor": "@boshqa"}
    assert counts(bot.events(reaction)) == (1, 0, 0)
    [stored] = lead(db).events
    assert (stored.external_id, stored.raw_actor_id) == ("tg:2:9:r:❤:7000000001", "7000000001")
    assert operator_of(db, "tg:2:9:r:❤:7000000001") == "Aziza"


def test_exact_time_replaces_the_guess_of_an_import(bot: Bot, db: Session) -> None:
    guess = {"after": timedelta(0), "time_estimated": True, "external_id": EVENT["external_id"]}
    make_event(db, lead(db), LeadStatus.KELADI, emoji="👍", **guess)
    db.commit()
    assert counts(bot.events(EVENT)) == (1, 0, 0)
    [event] = lead(db).events
    assert (event.occurred_at.minute, event.time_estimated) == (40, False)


def test_one_id_for_a_reaction_and_a_comment(bot: Bot, db: Session) -> None:
    """A mistake of the bot, but no reason to fail: the first time is in the history already."""
    comment = EVENT | {"kind": "comment", "emoji": None, "text": "keladi"}
    for event in (FIRST_CALL, SECOND_CALL, comment, FIRST_CALL, SECOND_CALL):
        assert counts(bot.events(event)) == (1, 0, 0)
    assert [event.occurred_at.hour for event in lead(db).events] == [4, 8]


def test_one_id_for_different_leads(bot: Bot, db: Session) -> None:
    """Also a mistake, and an error 500 would be worse: a bot repeats such a request for ever, and all that
    waits behind it never arrives."""
    bot.leads(LEAD | {"external_id": "tg:kanal:2"})
    other = {"lead_external_id": "tg:kanal:2"}
    comment = {"kind": "comment", "emoji": None, "text": "keladi"}
    third_call = FIRST_CALL | {"occurred_at": "2026-12-22T08:30:00Z"}
    # The first time stays in the history of one lead and has to make room once more under the other.
    for event in (
        FIRST_CALL,
        SECOND_CALL,
        SECOND_CALL | other,
        FIRST_CALL | comment | other,
        FIRST_CALL | other,
        third_call | other,
    ):
        assert counts(bot.events(event)) == (1, 0, 0)
    assert [event.occurred_at.hour for event in lead(db).events] == [4]
    assert lead(db, "tg:kanal:2").current_status_at == datetime(2026, 12, 22, 8, 30, tzinfo=UTC)


def test_refused_event_changes_nothing(bot: Bot, db: Session) -> None:
    bot.events(FIRST_CALL)
    assert counts(bot.events(SECOND_CALL | {"lead_external_id": "tg:kanal:yoq"})) == (0, 0, 1)
    assert counts(bot.events(FIRST_CALL)) == (0, 1, 0)
    assert [event.external_id for event in lead(db).events] == [EVENT["external_id"]]


def test_every_earlier_time_is_kept(bot: Bot, db: Session) -> None:
    longest = FIRST_CALL | {"external_id": "x" * 140}
    for hour in (5, 7, 6, 8):
        assert counts(bot.events(longest | {"occurred_at": f"2026-12-22T0{hour}:00:00Z"})) == (1, 0, 0)
    assert [event.occurred_at.hour for event in lead(db).events] == [5, 6, 7, 8]


def test_event_moves_to_the_right_lead(bot: Bot, db: Session) -> None:
    """A bot has named the wrong lead at first: both of them have to be corrected."""
    bot.leads(LEAD | {"external_id": "tg:kanal:2", "phones": ["00 222 22 22"]})
    bot.events(EVENT)
    assert counts(bot.events(EVENT | {"lead_external_id": "tg:kanal:2"})) == (1, 0, 0)
    assert (lead(db).current_status, lead(db).events_count) == (None, 0)
    assert (lead(db, "tg:kanal:2").current_status, lead(db, "tg:kanal:2").events_count) == ("keladi", 1)


def test_lead_that_is_known_by_its_copy_in_the_group(bot: Bot, db: Session) -> None:
    known = make_lead(db, received_at=tashkent("2026-12-22", "09:15"), external_id="tg:1:5")
    known.thread_external_id = "tg:2:9"
    make_event(db, known)
    db.commit()
    assert counts(bot.events(EVENT | {"lead_external_id": "tg:2:9"})) == (1, 0, 0)
    assert lead(db, "tg:1:5").events_count == 2


# --- Refused ----------------------------------------------------------------------------------------------


def test_unknown_lead_has_to_be_sent_again_later(bot: Bot, db: Session) -> None:
    early = EVENT | {"external_id": "tg:guruh:1", "lead_external_id": "tg:kanal:2"}
    response = bot.events(EVENT, early, COMMENT)
    assert response.json() == {
        "accepted": 2,
        "repeated": 0,
        "failed": 1,
        "errors": [
            {
                "index": 1,
                "external_id": "tg:guruh:1",
                "code": "lead_not_found",
                "field": "lead_external_id",
            }
        ],
    }
    bot.leads(LEAD | {"external_id": "tg:kanal:2"})
    assert counts(bot.events(early)) == (1, 0, 0)
    assert lead(db, "tg:kanal:2").current_status == LeadStatus.KELADI


ABSENT = object()


@pytest.mark.parametrize(
    ("changes", "code", "field"),
    [
        ({"external_id": ABSENT}, "required", "external_id"),
        ({"external_id": "x" * 141}, "too_long", "external_id"),
        ({"external_id": "ikki so'z"}, "invalid", "external_id"),
        ({"lead_external_id": ABSENT}, "required", "lead_external_id"),
        ({"lead_external_id": "x" * 121}, "too_long", "lead_external_id"),
        ({"occurred_at": ABSENT}, "required", "occurred_at"),
        ({"occurred_at": "2026-12-22T04:40:00"}, "time_without_zone", "occurred_at"),
        ({"occurred_at": "2026-12-23T04:40:00Z"}, "time_in_future", "occurred_at"),
        ({"occurred_at": 1}, "time_too_early", "occurred_at"),
        ({"kind": ABSENT}, "required", "kind"),
        ({"kind": "status"}, "unknown_value", "kind"),
        ({"emoji": ABSENT}, "required", "emoji"),
        ({"emoji": None}, "required", "emoji"),
        ({"emoji": " "}, "required", "emoji"),
        ({"emoji": "keladi"}, "invalid", "emoji"),
        ({"emoji": "\x00"}, "invalid", "emoji"),
        ({"emoji": "👍" * 33}, "too_long", "emoji"),
        ({"text": "ertaga"}, "not_allowed", "text"),
        ({"kind": "comment", "emoji": None}, "required", "text"),
        ({"kind": "comment", "emoji": None, "text": "\n"}, "required", "text"),
        ({"kind": "comment", "text": "ertaga"}, "not_allowed", "emoji"),
        ({"kind": "comment", "emoji": None, "text": "x" * 4097}, "too_long", "text"),
        ({"actor": "x" * 161}, "too_long", "actor"),
        ({"actor": 7000000001}, "invalid", "actor"),
        ({"status": "keladi"}, "unknown_field", "status"),
    ],
)
def test_wrong_fields(bot: Bot, db: Session, changes: dict[str, Any], code: str, field: str) -> None:
    record = {name: value for name, value in (EVENT | changes).items() if value is not ABSENT}
    assert problems(bot.events(record)) == [(0, code, field)]
    assert lead(db).events == []
