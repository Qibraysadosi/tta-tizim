"""The same leads and events sent live by a bot and imported from Telegram exports are counted once.

This is what docs/API.md promises to those who build the ids as it says.
"""

from __future__ import annotations

from datetime import timedelta
from itertools import permutations
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import ImportBatch, Lead, LeadEvent
from app.models.enums import ImportStatus
from tests.importers.conftest import Imports
from tests.ingest.conftest import Bot, counts
from tests.ingest.test_recalculation import assert_up_to_date
from tests.leads.exports import (
    AZIZA,
    CHANNEL_ID,
    GROUP_ID,
    SARDOR,
    SECOND,
    Channel,
    Chat,
    Group,
    at,
    card,
    encode,
    reaction,
)

DILNOZA, JASUR = card("Dilnoza Karimova", 1), card("Jasur Aliyev", 2, "Vizaj")


@pytest.fixture
def exports(session_factory: sessionmaker[Session], data_dir: Any) -> Imports:
    return Imports(session_factory, data_dir / "uploads")


def load(exports: Imports, chat: Chat) -> ImportBatch:
    batch = exports.load(encode(chat))
    assert batch.status == ImportStatus.DONE, batch.summary
    return batch


def channel() -> Channel:
    return Channel().post(11, 0, DILNOZA).post(12, 5, JASUR)


def group() -> Group:
    copies = Group().copy(101, SECOND, DILNOZA, reactions=[reaction("🆒", (AZIZA, 30))])
    copies.copy(102, 5 + SECOND, JASUR, reactions=[reaction("👍", (SARDOR, 45))])
    return copies.reply(103, 101, 31, "ko'tarmadi").reply(104, 102, 44, "ertaga keladi", by=SARDOR)


# What a bot sees at the same time: chat ids with -100, its own exact times, people by their Telegram ids.
def live_leads() -> list[dict[str, Any]]:
    posts = ((11, 0, DILNOZA), (12, 5, JASUR))
    return [
        {
            "external_id": f"tg:-100{CHANNEL_ID}:{number}",
            "received_at": int(at(minute).timestamp()),
            "raw_text": text,
        }
        for number, minute, text in posts
    ]


def live_event(number: int, lead: int, minute: float, person: str, **what: Any) -> dict[str, Any]:
    message = f"tg:-100{GROUP_ID}:{number}"
    return {
        "external_id": f"{message}:r:{what['emoji']}:{person}" if "emoji" in what else message,
        "lead_external_id": f"tg:-100{CHANNEL_ID}:{lead}",
        "occurred_at": at(minute).isoformat(),
        "actor": person,
        "kind": "reaction" if "emoji" in what else "comment",
        **what,
    }


def live_events() -> list[dict[str, Any]]:
    aziza, sardor = (person.id.removeprefix("user") for person in (AZIZA, SARDOR))
    return [
        live_event(101, 11, 30, aziza, emoji="🆒"),
        live_event(103, 11, 31, aziza, text="ko'tarmadi"),
        live_event(104, 12, 44, sardor, text="ertaga keladi"),
        live_event(102, 12, 45, sardor, emoji="👍"),
    ]


def everything(db: Session) -> list[Any]:
    """Leads and events without row ids; how a person is written differs between the two sources."""
    db.expire_all()
    leads = select(
        Lead.external_id,
        Lead.thread_external_id,
        Lead.received_at,
        Lead.raw_text,
        Lead.full_name,
        Lead.current_status,
        Lead.events_count,
        Lead.first_response_sec,
        Lead.duplicate_of_id,
    )
    events = select(
        LeadEvent.external_id,
        Lead.external_id,
        LeadEvent.occurred_at,
        LeadEvent.text,
        LeadEvent.status_code,
        LeadEvent.operator_id,
        LeadEvent.removed_at,
    ).join(Lead, Lead.id == LeadEvent.lead_id)
    return [
        list(db.execute(leads.order_by(Lead.external_id)).tuples()),
        list(db.execute(events.order_by(LeadEvent.external_id)).tuples()),
    ]


@pytest.fixture
def expected(db: Session, exports: Imports) -> list[Any]:
    """What the two exports give without any bot."""
    load(exports, channel())
    load(exports, group())
    result = everything(db)
    assert [len(part) for part in result] == [2, 4]
    db.query(Lead).delete()
    db.query(ImportBatch).delete()
    db.commit()
    return result


@pytest.mark.parametrize("order", list(permutations(("bot", "channel", "group"))), ids="-".join)
def test_every_order_gives_the_same_result(
    bot: Bot, exports: Imports, db: Session, expected: list[Any], order: tuple[str, ...]
) -> None:
    for step in order:
        if step == "bot":
            assert sum(counts(bot.leads(*live_leads()))[:2]) == 2
            assert sum(counts(bot.events(*live_events()))[:2]) == 4
        else:
            load(exports, channel() if step == "channel" else group())
        assert len(everything(db)[0]) == 2
        assert_up_to_date(db)
    assert everything(db) == expected


def test_reaction_that_was_set_again(bot: Bot, exports: Imports, db: Session) -> None:
    """🆒 after the first call, taken off, and 🆒 again after the second one.

    Two exports, one after each call, must tell the same as a bot that was there all the time.
    """

    def history() -> list[Any]:
        """Since when a reaction is gone the bot cannot know, only that it is not the latest one."""
        leads, events = everything(db)
        return [leads, [event[:-1] for event in events]]

    def copy(minute: float) -> Group:
        return Group().copy(101, SECOND, DILNOZA, reactions=[reaction("🆒", (AZIZA, minute))])

    load(exports, Channel().post(11, 0, DILNOZA))
    load(exports, copy(30))
    load(exports, copy(200))
    expected = history()
    assert [(event[2] - at(0)) / timedelta(minutes=1) for event in expected[1]] == [200, 30]
    db.query(Lead).delete()
    db.query(ImportBatch).delete()
    db.commit()

    aziza = AZIZA.id.removeprefix("user")
    bot.leads(live_leads()[0])
    for minute in (30, 200):
        assert counts(bot.events(live_event(101, 11, minute, aziza, emoji="🆒"))) == (1, 0, 0)
    load(exports, copy(200))
    assert history() == expected
    assert_up_to_date(db)


def test_bot_and_group_without_the_channel(bot: Bot, exports: Imports, db: Session) -> None:
    """The group has everything, so some will never export the channel."""
    bot.leads(live_leads()[0])
    load(exports, group())
    bot.leads(*live_leads())
    leads, events = everything(db)
    assert [lead[:2] for lead in leads] == [
        (f"tg:{CHANNEL_ID}:11", f"tg:{GROUP_ID}:101"),
        (f"tg:{CHANNEL_ID}:12", f"tg:{GROUP_ID}:102"),
    ]
    assert len(events) == 4


def test_copy_on_the_other_side_of_midnight(bot: Bot, exports: Imports, db: Session) -> None:
    """The lead moves from the day of the copy to the day of the post."""
    midnight = 14 * 60
    load(exports, Group().copy(101, midnight, DILNOZA))
    lead = live_leads()[0] | {"received_at": at(midnight - SECOND).isoformat()}
    assert counts(bot.leads(lead)) == (1, 0, 0)
    assert len(everything(db)[0]) == 1
    assert_up_to_date(db)


def test_copy_goes_to_the_post_with_the_same_text(bot: Bot, exports: Imports, db: Session) -> None:
    load(exports, Group().copy(102, 2, JASUR))
    first, second = live_leads()
    assert counts(bot.leads(first, second | {"received_at": at(2).isoformat()})) == (2, 0, 0)
    leads, _ = everything(db)
    assert [lead[:2] for lead in leads] == [
        (f"tg:{CHANNEL_ID}:11", None),
        (f"tg:{CHANNEL_ID}:12", f"tg:{GROUP_ID}:102"),
    ]


def test_leads_that_are_two_already_are_never_merged(bot: Bot, exports: Imports, db: Session) -> None:
    """The bot has forgotten the text at first, so nothing told that the copy is the same lead."""
    load(exports, Group().copy(101, SECOND, DILNOZA))
    assert counts(bot.leads(live_leads()[0] | {"raw_text": None, "full_name": "Dilnoza"})) == (1, 0, 0)
    assert counts(bot.leads(live_leads()[0])) == (1, 0, 0)
    leads, _ = everything(db)
    assert [lead[:2] for lead in leads] == [
        (f"tg:{CHANNEL_ID}:11", None),
        (f"tg:{GROUP_ID}:101", f"tg:{GROUP_ID}:101"),
    ]


def test_same_form_sent_twice_stays_two_leads(bot: Bot, exports: Imports, db: Session) -> None:
    load(exports, Group().copy(101, SECOND, DILNOZA))
    twice = [live_leads()[0], live_leads()[0] | {"external_id": f"tg:{CHANNEL_ID}:12"}]
    assert counts(bot.leads(*twice)) == (2, 0, 0)
    assert len(everything(db)[0]) == 2


def test_same_form_sent_again_does_not_replace_a_complete_lead(
    bot: Bot, exports: Imports, db: Session
) -> None:
    load(exports, channel())
    load(exports, group())
    again = live_leads()[0] | {"external_id": f"tg:{CHANNEL_ID}:13", "received_at": at(2).isoformat()}
    assert counts(bot.leads(again)) == (1, 0, 0)
    leads, _ = everything(db)
    assert [lead[:2] for lead in leads] == [
        (f"tg:{CHANNEL_ID}:11", f"tg:{GROUP_ID}:101"),
        (f"tg:{CHANNEL_ID}:12", f"tg:{GROUP_ID}:102"),
        (f"tg:{CHANNEL_ID}:13", None),
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {"external_id": "sayt:11"},  # not a post of a Telegram channel
        {"raw_text": JASUR},
        {"received_at": (at(0) + timedelta(minutes=6)).isoformat()},
    ],
)
def test_other_leads_are_not_taken_for_a_copy(
    bot: Bot, exports: Imports, db: Session, changes: dict[str, Any]
) -> None:
    load(exports, Group().copy(101, SECOND, DILNOZA))
    assert counts(bot.leads(live_leads()[0] | changes)) == (1, 0, 0)
    assert len(everything(db)[0]) == 2
