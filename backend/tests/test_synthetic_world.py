"""The invented training centre: always the same, of the agreed size, and nobody in it is real (TZ 4.13)."""

from __future__ import annotations

from collections import Counter
from datetime import date
from pathlib import Path

from sintetik.world import WorldConfig, build_world
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.models import Lead, LeadPhone
from app.models.enums import ParseState
from app.services import demo

END = date(2026, 12, 22)
SMALL = WorldConfig(end=END, days=90, leads=300, citizens=120, groups=5)


def test_same_seed_gives_the_same_world_without_real_numbers() -> None:
    first, second = build_world(SMALL), build_world(SMALL)
    assert [lead.text for lead in first.leads] == [lead.text for lead in second.leads]
    assert [citizen.attendance for citizen in first.citizens] == [c.attendance for c in second.citizens]
    people = [lead.person for lead in first.leads if lead.person] + [c.person for c in first.citizens]
    numbers = {n for person in people for n in (person.phone, person.extra_phone) if n}
    assert all(number.startswith("00") and len(number) == 9 for number in numbers)


def test_full_world_has_the_agreed_size() -> None:
    world = build_world(WorldConfig(end=END))
    assert 7_800 <= len(world.leads) <= 8_200
    assert len(world.citizens) == 1_500
    assert 38 <= len(world.groups) <= 42
    assert len({lead.person.district for lead in world.leads if lead.person}) >= 25
    assert all(len(group.lesson_days) == 30 for group in world.groups)


def test_the_importers_find_exactly_what_the_world_contains(
    session_factory: sessionmaker[Session], data_dir: Path, tmp_path: Path
) -> None:
    for batch in demo.fill(session_factory, tmp_path, SMALL, "demo-parol-2026"):
        assert batch.rows_error == 0, batch.file_name
    cards = [lead for lead in build_world(SMALL).leads if lead.person]
    with session_factory() as db:
        statuses = db.scalars(select(Lead.current_status).where(Lead.parse_state != ParseState.UNRECOGNIZED))
        assert Counter(statuses) == Counter(lead.final_status for lead in cards)
        numbers = db.scalars(select(LeadPhone.e164).where(LeadPhone.is_valid)).all()
    assert numbers
    assert all(number and number.startswith("+99800") for number in numbers)
