"""Derived data after a request: only the touched leads and days are recalculated, and nothing is missed.

The measure is always the same: a full recalculation afterwards must not find anything to change.
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Course, KpiDaily, Lead, LeadEvent, Match, Setting
from app.models.enums import EventKind, KpiDimension, LeadStatus, MatchRule, ParseState, VoucherStatus
from app.services import ingest
from app.services.app_settings import AppSettings
from app.services.duplicates import link_duplicates
from app.services.leads_card import CardFormats
from app.services.leads_state import DERIVED, refresh_leads
from app.services.matching import recompute_matches
from app.services.metrics.daily import rebuild_daily
from app.services.recalculate import Change, recompute
from tests.factories import make_citizen, make_event, make_lead, make_operator, phone, tashkent
from tests.ingest.conftest import EVENT, LEAD, NOW, Bot, counts

SETTINGS = AppSettings()
Snapshot = list[Any]


def derived(db: Session) -> Snapshot:
    """Everything that follows from the leads and events."""
    db.expire_all()
    columns = [getattr(Lead, name) for name in (*DERIVED, "duplicate_of_id")]
    matches = select(Match.lead_id, Match.citizen_id, Match.is_found, Match.rule, Match.flags)
    return [
        list(db.execute(select(Lead.id, *columns).order_by(Lead.id)).tuples()),
        list(db.execute(matches.order_by(Match.lead_id)).tuples()),
        sorted(tuple(row) for row in db.execute(select(KpiDaily.__table__))),
    ]


def recalculate_all(db: Session) -> None:
    refresh_leads(db, SETTINGS)
    link_duplicates(db)
    recompute_matches(db, SETTINGS.matching)
    rebuild_daily(db, SETTINGS)
    db.commit()


def assert_up_to_date(db: Session) -> None:
    before = derived(db)
    recalculate_all(db)
    assert before == derived(db)


def day_row(db: Session, day: date, dimension: KpiDimension = KpiDimension.ALL) -> KpiDaily | None:
    db.expire_all()
    return db.scalar(select(KpiDaily).where(KpiDaily.day == day, KpiDaily.dimension == dimension))


def send_time(moment: datetime) -> str:
    return moment.isoformat()


# --- One by one -------------------------------------------------------------------------------------------


def test_everything_follows_a_lead(bot: Bot, db: Session) -> None:
    citizen = make_citizen(db, status_code=VoucherStatus.OQIYAPTI)
    first = make_lead(db, received_at=tashkent("2026-12-01"), phones=[phone(1112233)])
    recalculate_all(db)
    assert counts(bot.leads(LEAD)) == (1, 0, 0)

    db.expire_all()
    lead = db.scalars(select(Lead).where(Lead.external_id == LEAD["external_id"])).one()
    assert lead.duplicate_of_id == first.id
    match = db.scalars(select(Match).where(Match.lead_id == lead.id)).one()
    assert (match.is_found, match.rule, match.citizen_id) == (True, MatchRule.Q1, citizen.id)
    today = day_row(db, date(2026, 12, 22))
    assert today
    assert (today.leads, today.first_time, today.studying) == (1, 0, 1)
    assert_up_to_date(db)


def test_day_of_a_corrected_time_is_emptied(bot: Bot, db: Session) -> None:
    comment = EVENT | {"kind": "comment", "emoji": None, "text": "keladi"}
    bot.leads(LEAD)
    bot.events(comment)
    assert counts(bot.leads(LEAD | {"received_at": "2026-12-15T04:15:00Z"})) == (1, 0, 0)
    old, new = day_row(db, date(2026, 12, 22)), day_row(db, date(2026, 12, 15))
    assert old is None
    assert new
    assert (new.leads, new.processed) == (1, 1)
    assert_up_to_date(db)

    bot.events(comment | {"occurred_at": "2026-12-16T04:15:00Z"})
    assert day_row(db, date(2026, 12, 22), KpiDimension.OPERATOR) is None
    assert day_row(db, date(2026, 12, 16), KpiDimension.OPERATOR)
    assert_up_to_date(db)


def test_application_that_arrives_late_changes_the_later_ones(bot: Bot, db: Session) -> None:
    """The first application becomes a repeated one, and stops counting as a new person on its day."""
    later = LEAD | {"external_id": "tg:kanal:2", "received_at": "2026-12-20T04:15:00Z"}
    bot.leads(later)
    bot.events(EVENT | {"lead_external_id": "tg:kanal:2", "occurred_at": "2026-12-21T04:15:00Z"})
    before = day_row(db, date(2026, 12, 20))
    assert before
    assert before.first_time == 1

    bot.leads(LEAD | {"external_id": "tg:kanal:1", "received_at": "2026-12-10T04:15:00Z"})
    after = day_row(db, date(2026, 12, 20))
    assert after
    assert (after.leads, after.first_time) == (1, 0)
    assert_up_to_date(db)


def test_corrected_phone_frees_the_leads_that_pointed_here(bot: Bot, db: Session) -> None:
    days = ("2026-12-10", "2026-12-12", "2026-12-14")
    for number, day in enumerate(days):
        bot.leads(LEAD | {"external_id": f"tg:kanal:{number}", "received_at": f"{day}T04:15:00Z"})
    first = LEAD | {"external_id": "tg:kanal:0", "received_at": f"{days[0]}T04:15:00Z"}
    bot.leads(first | {"phones": ["00 999 99 99"], "full_name": "Malika Rahimova"})
    first_time = [row.first_time for day in days if (row := day_row(db, date.fromisoformat(day)))]
    assert first_time == [1, 1, 0]
    assert_up_to_date(db)


def test_comment_moves_a_nameless_reaction_of_an_import(bot: Bot, db: Session) -> None:
    """The export did not know when the reaction was set; now both its operator and its day are known."""
    lead = make_lead(db, received_at=tashkent("2026-12-18"), external_id="tg:1:5")
    make_event(db, lead, LeadStatus.KELADI, after=timedelta(0), time_estimated=True, emoji="👍")
    recalculate_all(db)
    assert day_row(db, date(2026, 12, 18), KpiDimension.OPERATOR)

    comment = EVENT | {"lead_external_id": "tg:1:5", "kind": "comment", "emoji": None, "text": "keladi"}
    assert counts(bot.events(comment)) == (1, 0, 0)
    assert day_row(db, date(2026, 12, 18), KpiDimension.OPERATOR) is None
    assert_up_to_date(db)


def test_repeated_records_cost_no_recalculation(
    bot: Bot, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    bot.leads(LEAD)
    bot.events(EVENT)

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("nothing has changed")

    for step in ("refresh_leads", "link_duplicates", "recompute_matches", "rebuild_daily"):
        monkeypatch.setattr(ingest, step, refuse)
    assert counts(bot.leads(LEAD)) == (0, 1, 0)
    assert counts(bot.events(EVENT)) == (0, 1, 0)


def test_only_the_touched_leads_are_recalculated(bot: Bot, db: Session) -> None:
    """A mark that a recalculation would wipe out survives in all other leads and days."""
    other = make_lead(db, received_at=tashkent("2026-12-20"), events_count=7)
    db.add(KpiDaily(day=date(2026, 12, 20), dimension=KpiDimension.ALL, key=0, leads=77))
    db.commit()
    bot.leads(LEAD)
    bot.events(EVENT)
    untouched = day_row(db, date(2026, 12, 20))
    assert untouched
    assert (untouched.leads, db.get_one(Lead, other.id).events_count) == (77, 7)
    assert db.scalar(select(Match).where(Match.lead_id == other.id)) is None


# --- After a change of the settings -----------------------------------------------------------------------

# Cards of a bot whose words the panel does not know yet.
UNKNOWN_CARDS: dict[str, dict[str, Any]] = {
    "sayt:1": {"raw_text": "Chatbotdan xabar\nKimdan: Olim\nSoha: buxgalteriya"},
    "sayt:2": {
        "raw_text": "Kimdan: Nodira\nSoha: uqalash",
        "full_name": "Rahimova Nodira",
        "phones": ["00 3"],
    },
    "sayt:3": {"raw_text": "Malika uqalash, 00 111 22 33"},
    "sayt:4": {"full_name": "Lola", "course": "uqalash"},
}


def test_cards_that_the_panel_learns_to_read(bot: Bot, db: Session) -> None:
    """The result is the same as if the bot sent everything once more."""

    def rows() -> list[Any]:
        db.expire_all()
        columns = (
            Lead.raw_name,
            Lead.raw_course,
            Lead.course_id,
            Lead.parse_state,
            Lead.parse_format,
            Lead.age,
        )
        return list(db.execute(select(*columns).order_by(Lead.external_id)).tuples())

    records = [
        {"external_id": external_id, "received_at": "2026-12-22T04:15:00Z", **record}
        for external_id, record in UNKNOWN_CARDS.items()
    ]
    assert counts(bot.leads(*records)) == (4, 0, 0)
    assert [row[:3] for row in rows()] == [
        ("", None, None),
        ("Rahimova Nodira", None, None),
        ("Malika uqalash", None, None),
        ("Lola", "uqalash", None),
    ]
    massage = db.scalars(select(Course).where(Course.name == "Massaj")).one()
    massage.aliases = ["uqalash"]
    words = CardFormats(name=("ism", "kimdan"), course=("kurs", "soha")).model_dump(mode="json")
    db.add(Setting(key="cards", value=words))
    db.commit()
    recompute(db, {Change.CARDS, Change.COURSES})
    db.commit()
    learnt = rows()
    assert [(row[0], row[1], row[3]) for row in learnt] == [
        ("Olim", "buxgalteriya", ParseState.OK),
        ("Rahimova Nodira", "uqalash", ParseState.OK),
        ("Malika", "uqalash", ParseState.OK),
        ("Lola", "uqalash", ParseState.OK),
    ]
    assert [row[2] for row in learnt[1:]] == [massage.id] * 3
    assert counts(bot.leads(*records)) == (0, 4, 0)
    assert rows() == learnt
    assert_up_to_date(db)


# --- Many at random ---------------------------------------------------------------------------------------


LEADS = 25


class World:
    """Few phones, few names, few days: records collide with each other all the time."""

    NAMES = ("Dilnoza Karimova", "Dilnoza", "Каримова Дилноза", "Malika Rahimova", "Jasur Aliyev", "")
    COURSES = ("Massaj", "Vizaj", "massaj, vizaj", "ingliz tili", None)
    ACTORS = ("@operator_username", "7000000002", "Yordamchi", "Lola", None)
    TEXTS = ("Malika, 00 000 00 02, massaj, Chilonzor", "Hammaga salom", None)

    def __init__(self, seed: int) -> None:
        self.random = random.Random(seed)

    def moment(self) -> str:
        return send_time(NOW - timedelta(minutes=self.random.randrange(6 * 24 * 60)))

    def lead(self, number: int | None = None) -> dict[str, Any]:
        choice = self.random.choice
        return {
            "external_id": f"tg:1:{self.random.randrange(LEADS) if number is None else number}",
            "received_at": self.moment(),
            "raw_text": choice(self.TEXTS),
            "full_name": choice(self.NAMES),
            "phones": [phone(self.random.randrange(8)) for _ in range(self.random.randrange(3))],
            "course": choice(self.COURSES),
            "source": choice(("meta_form", "site", None)),
        }

    def event(self) -> dict[str, Any]:
        is_reaction = self.random.random() < 0.6
        return {
            "external_id": f"tg:2:{self.random.randrange(60)}",
            "lead_external_id": f"tg:1:{self.random.randrange(LEADS + 2)}",
            "occurred_at": self.moment(),
            "kind": EventKind.REACTION if is_reaction else EventKind.COMMENT,
            "emoji": self.random.choice("👍👎🆒💔🔥") if is_reaction else None,
            "text": None if is_reaction else self.random.choice(("ertaga", "ko'tarmadi")),
            "actor": self.random.choice(self.ACTORS),
        }


@pytest.mark.parametrize("seed", range(6))
def test_any_order_of_requests_ends_like_a_full_recalculation(bot: Bot, db: Session, seed: int) -> None:
    world = World(seed)
    make_operator(db, "Yordamchi", counts_in_reports=False)
    make_citizen(db, "Каримова Дилноза", phones=[phone(1)], status_code=VoucherStatus.OQIYAPTI)
    make_citizen(db, "Раҳимова Малика", added_on=date(2026, 9, 1), status_code=VoucherStatus.TUGATGAN)
    for _ in range(6):
        make_lead(
            db,
            world.random.choice(world.NAMES),
            received_at=NOW - timedelta(days=world.random.randrange(6)),
            phones=[phone(world.random.randrange(8))],
        )
    recalculate_all(db)
    bot.leads(*(world.lead(number) for number in range(LEADS)))
    assert_up_to_date(db)
    for _ in range(25):
        size = world.random.randrange(1, 5)
        if world.random.random() < 0.4:
            response = bot.leads(*(world.lead() for _ in range(size)))
        else:
            response = bot.events(*(world.event() for _ in range(size)))
        assert sum(counts(response)) == size
        assert_up_to_date(db)
    # Otherwise the test would not have tested much.
    assert len(list(db.scalars(select(LeadEvent)))) > 10
    assert len(list(db.scalars(select(Lead).where(Lead.duplicate_of_id.is_not(None))))) > 3
    assert len(list(db.scalars(select(Match).where(Match.is_found)))) > 3
