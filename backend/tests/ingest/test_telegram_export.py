"""The same leads and events sent live by a bot and imported from Telegram exports are counted once.

This is what docs/API.md promises to those who build the ids as it says.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from itertools import permutations
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import ImportBatch, KpiDaily, Lead, LeadEvent
from app.models.enums import ImportStatus, LeadStatus
from app.services.recalculate import Change, recompute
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
AZIZA_ID = AZIZA.id.removeprefix("user")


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


def days(db: Session) -> list[Any]:
    """The numbers that the pages show, day by day."""
    db.expire_all()
    return sorted(tuple(row) for row in db.execute(select(KpiDaily.__table__)))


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

    Two exports, one after each call, must tell the same as a bot that was there all the time: also the
    numbers of every single day.
    """
    day = 24 * 60

    def copy(minute: float) -> Group:
        return Group().copy(101, SECOND, DILNOZA, reactions=[reaction("🆒", (AZIZA, minute))])

    load(exports, Channel().post(11, 0, DILNOZA))
    load(exports, copy(30))
    load(exports, copy(day))
    expected = [*everything(db), days(db)]
    assert [(event[2] - at(0)) / timedelta(minutes=1) for event in expected[1]] == [day, 30]
    db.query(Lead).delete()
    db.query(ImportBatch).delete()
    db.query(KpiDaily).delete()
    db.commit()

    bot.leads(live_leads()[0])
    for minute in (30, day):
        assert counts(bot.events(live_event(101, 11, minute, AZIZA_ID, emoji="🆒"))) == (1, 0, 0)
    assert days(db) == expected[2]
    load(exports, copy(day))
    assert [*everything(db), days(db)] == expected
    assert_up_to_date(db)


def test_export_that_is_older_than_the_latest_reaction(bot: Bot, exports: Imports, db: Session) -> None:
    """It takes a while to export the group and to upload it. What the bot has told meanwhile is not in the
    file, and that is no sign of a reaction that was taken off."""

    def status() -> LeadStatus | None:
        db.expire_all()
        return db.scalar(select(Lead.current_status).where(Lead.external_id == f"tg:{CHANNEL_ID}:11"))

    bot.leads(*live_leads())
    load(exports, group())
    later = live_event(101, 11, 90, AZIZA_ID, emoji="👍")
    assert counts(bot.events(later)) == (1, 0, 0)
    load(exports, group().reply(105, 102, 60, "rahmat"))  # the last message of the file
    assert status() == LeadStatus.KELADI
    load(exports, group().reply(105, 102, 60, "rahmat").reply(106, 102, 120, "xayr"))
    assert status() == LeadStatus.KOTARMADI  # now the export is newer than the reaction
    assert_up_to_date(db)


# --- What only the bot knows ------------------------------------------------------------------------------


STATED = {
    "source": "instagram_bot",
    "full_name": "Karimova Dilnoza Alisher qizi",
    "phones": ["00 555 55 55"],
    "age": 25,
    "district": "Chilonzor",
    "course": "Vizaj",
}


def fields(db: Session, external_id: str = f"tg:{CHANNEL_ID}:11") -> dict[str, Any]:
    db.expire_all()
    lead = db.scalars(select(Lead).where(Lead.external_id == external_id)).one()
    return {
        "source": lead.source.code,
        "full_name": lead.raw_name,
        "phones": [phone.raw for phone in lead.phones],
        "age": lead.age,
        "district": lead.raw_district,
        "course": lead.raw_course,
    }


@pytest.mark.parametrize("has_card", [True, False])
@pytest.mark.parametrize("export", [channel, group], ids=["channel", "group"])
def test_export_does_not_wipe_out_what_the_bot_has_stated(
    bot: Bot, exports: Imports, db: Session, export: Callable[[], Chat], has_card: bool
) -> None:
    """The bot knows more than the card says. Exports come every day, and changes of the settings lead to
    another look at all cards: neither may lose it."""
    sent = live_leads()[0] | STATED | ({} if has_card else {"raw_text": None})
    if not has_card and export is group:
        pytest.skip("without its text nothing tells that the copy is the same lead")
    assert counts(bot.leads(sent)) == (1, 0, 0)
    load(exports, export())
    assert fields(db) == STATED
    recompute(db, list(Change))
    db.commit()
    assert fields(db) == STATED
    load(exports, channel())
    load(exports, group())
    assert fields(db) == STATED
    assert counts(bot.leads(sent | {"raw_text": DILNOZA})) == (0, 1, 0)
    assert_up_to_date(db)


def test_fields_from_the_card_follow_it_when_the_post_is_edited(
    bot: Bot, exports: Imports, db: Session
) -> None:
    """The bot does not notice that. Only the course is its own word."""
    bot.leads(
        live_leads()[0] | {"full_name": "Dilnoza Karimova", "phones": ["+998000010000"], "course": "Vizaj"}
    )
    edited = card("Dilnoza Rahimova", 9).replace("Yoshi: 24", "Yoshi: 34")
    load(exports, Channel().post(11, 0, edited))
    assert fields(db) == {
        "source": "meta_form",
        "full_name": "Dilnoza Rahimova",
        "phones": ["00 009 00 00"],
        "age": 34,
        "district": "Yunusobod",
        "course": "Vizaj",
    }


def test_unknown_source_is_still_guessed(bot: Bot, exports: Imports, db: Session) -> None:
    bot.leads(live_leads()[0] | {"source": "other"})
    load(exports, channel())
    assert fields(db)["source"] == "meta_form"


def test_source_that_the_user_names_at_the_upload(bot: Bot, exports: Imports, db: Session) -> None:
    bot.leads(live_leads()[0] | {"source": "instagram_bot"})
    batch = exports.upload(encode(channel())).batch
    with exports.session_factory() as session:
        session.get_one(ImportBatch, batch.id).options = {"source": "site"}
        session.commit()
    exports.run(batch)
    assert fields(db)["source"] == "site"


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


def test_copy_whose_spaces_differ(bot: Bot, exports: Imports, db: Session) -> None:
    """The bot sends the text that it has written itself. Whichever comes first, it is one lead."""
    written = DILNOZA.replace("\n", " \n\n").upper()
    for steps in (("group", "bot"), ("bot", "group")):
        for step in steps:
            if step == "group":
                load(exports, Group().copy(101, SECOND, DILNOZA))
            else:
                bot.leads(live_leads()[0] | {"raw_text": written})
        assert [lead[:2] for lead in everything(db)[0]] == [(f"tg:{CHANNEL_ID}:11", f"tg:{GROUP_ID}:101")]
        db.query(Lead).delete()
        db.query(ImportBatch).delete()
        db.commit()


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
