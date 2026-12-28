"""The invented training centre: always the same, of the agreed size, and nobody in it is real (TZ 4.13)."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from datetime import date, datetime, time
from pathlib import Path

import pytest
from sintetik.world import TZ, WorldConfig, build_world
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    AdSpend,
    Attendance,
    ImportBatch,
    Lead,
    LeadEvent,
    LeadPhone,
    SheetEnrollment,
    VoucherCitizen,
)
from app.models.enums import ParseState
from app.services import demo

END = date(2026, 12, 22)
SMALL = WorldConfig(end=END, days=90, leads=300, citizens=120, groups=5)
UNTIDY = replace(SMALL, has_mistakes=True)


def test_same_seed_gives_the_same_world_without_real_numbers() -> None:
    first, second = build_world(SMALL), build_world(SMALL)
    assert [lead.text for lead in first.leads] == [lead.text for lead in second.leads]
    assert [citizen.attendance for citizen in first.citizens] == [c.attendance for c in second.citizens]
    people = [lead.person for lead in first.leads if lead.person] + [c.person for c in first.citizens]
    numbers = {n for person in people for n in (person.phone, person.extra_phone) if n}
    assert all(number.startswith("00") and len(number) == 9 for number in numbers)


def test_mistakes_change_nothing_else() -> None:
    """Otherwise every new mistake would be another world, with other numbers in all tests."""
    tidy, untidy = build_world(SMALL), build_world(UNTIDY)
    added = [lead for lead in untidy.leads if lead.source == "unreadable"]
    assert len(added) == 3
    assert [lead.text for lead in untidy.leads if lead not in added] == [lead.text for lead in tidy.leads]
    ids, times = ([getattr(lead, name) for lead in untidy.leads] for name in ("message_id", "at"))
    assert (ids, times) == (sorted(set(ids)), sorted(times))
    assert [c.attendance for c in untidy.citizens] == [c.attendance for c in tidy.citizens]


def test_nothing_of_the_last_day_happens_after_the_present_moment() -> None:
    """The demo may be made in the morning, and the panel must not show calls of the afternoon."""
    morning = build_world(replace(SMALL, now=time(9, 30)))
    until = datetime.combine(END, time(9, 30), tzinfo=TZ)
    moments = [lead.at for lead in morning.leads] + [e.at for lead in morning.leads for e in lead.events]
    assert max(moments) <= until
    assert max(day for citizen in morning.citizens for day in citizen.attendance) < END  # no lesson yet
    assert max(lead.at for lead in build_world(SMALL).leads) > until


def test_full_world_has_the_agreed_size() -> None:
    world = build_world(WorldConfig(end=END))
    assert 7_800 <= len(world.leads) <= 8_200
    assert len(world.citizens) == 1_500
    assert 38 <= len(world.groups) <= 42
    assert len({lead.person.district for lead in world.leads if lead.person}) >= 25
    assert all(len(group.lesson_days) == 30 for group in world.groups)


def _problems(batch: ImportBatch) -> dict[str, int]:
    return dict(Counter(error["code"] for error in batch.errors))


def test_the_importers_find_exactly_what_the_world_contains(
    session_factory: sessionmaker[Session], data_dir: Path, tmp_path: Path
) -> None:
    """Also the mistakes, one by one; they stop no import and cost nobody else anything."""
    batches = list(demo.fill(session_factory, tmp_path, SMALL, "demo-parol-2026"))
    assert {batch.file_name: (batch.rows_error, _problems(batch)) for batch in batches} == {
        "telegram-kanal.json": (0, {}),
        "telegram-guruh.json": (0, {}),
        "kursga-yozilganlar.xlsx": (3, {"no_name_and_phone": 3, "phone_invalid": 1}),
        "vaucherlar.xlsx": (1, {"no_name": 1, "date_invalid": 4}),
        "davomat.xlsx": (0, {"hours_invalid": 2}),  # one in each month; the student is taken all the same
        "reklama-sarfi.csv": (3, {"campaign_missing": 1, "spend_invalid": 1, "day_invalid": 1}),
    }
    assert [batch.summary["cards"]["unrecognized"] for batch in batches[:2]] == [3, 3]

    world = build_world(UNTIDY)
    cards = [lead for lead in world.leads if lead.person]
    with session_factory() as db:
        statuses = db.scalars(select(Lead.current_status).where(Lead.parse_state != ParseState.UNRECOGNIZED))
        assert Counter(statuses) == Counter(lead.final_status for lead in cards)
        texts = db.scalars(select(Lead.raw_text).where(Lead.parse_state == ParseState.UNRECOGNIZED)).all()
        assert Counter(texts) == Counter(lead.text for lead in world.leads if lead.source == "unreadable")
        comments = sum(bool(event.comment) for lead in cards for event in lead.events)
        assert db.scalar(select(func.count()).where(LeadEvent.text.is_not(None))) == comments
        assert db.scalar(select(func.count()).select_from(VoucherCitizen)) == len(world.citizens) - 1
        spent = db.scalar(select(func.sum(AdSpend.spend)))
        assert float(spent or 0) == pytest.approx(sum(ad.spend for ad in world.ads))
        numbers = db.scalars(select(LeadPhone.e164).where(LeadPhone.is_valid)).all()
        listed = db.scalars(select(SheetEnrollment.phones)).all()
        hours = db.scalar(select(func.sum(Attendance.hours))) or 0
    assert float(hours) == pytest.approx(sum(sum(c.attendance.values()) for c in world.citizens), rel=0.01)
    assert numbers
    assert all(number and number.startswith("+99800") for number in numbers)
    assert all(number.startswith("+99800") for phones in listed for number in phones)
