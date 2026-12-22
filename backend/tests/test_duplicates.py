from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.models import Lead
from app.services.duplicates import link_duplicates
from tests.factories import make_lead, phone, tashkent

START = tashkent("2026-12-01")


def _lead(db: Session, day: int, name: str, *phones: int) -> Lead:
    return make_lead(
        db, name, received_at=START + timedelta(days=day), phones=[phone(number) for number in phones]
    )


def _originals(db: Session, *leads: Lead) -> list[int | None]:
    for lead in leads:
        db.refresh(lead)
    return [lead.duplicate_of_id for lead in leads]


def test_same_primary_phone_points_to_the_first_lead(db: Session) -> None:
    third = _lead(db, 3, "Dilnoza", 1)
    first = _lead(db, 1, "Karimova Dilnoza", 1)
    second = _lead(db, 2, "Karimova Malika", 1)
    assert link_duplicates(db) == 2
    assert _originals(db, first, second, third) == [None, first.id, first.id]


def test_shared_extra_phone_needs_the_same_name(db: Session) -> None:
    first = _lead(db, 1, "Karimova Dilnoza", 1, 9)
    same_person = _lead(db, 2, "Дилноза Каримова", 2, 9)
    mother = _lead(db, 3, "Karimova Zulfiya", 9)
    link_duplicates(db)
    assert _originals(db, first, same_person, mother) == [None, first.id, None]


def test_chain_always_points_to_the_very_first_lead(db: Session) -> None:
    first = _lead(db, 1, "Karimova Dilnoza", 1)
    second = _lead(db, 2, "Karimova Dilnoza", 1, 2)
    third = _lead(db, 3, "Karimova Dilnoza", 2)
    link_duplicates(db)
    assert _originals(db, first, second, third) == [None, first.id, first.id]


def test_leads_without_phones_are_never_linked(db: Session) -> None:
    first, second = _lead(db, 1, "Dilnoza"), _lead(db, 2, "Dilnoza")
    assert link_duplicates(db) == 0
    assert _originals(db, first, second) == [None, None]


def test_partial_run_touches_only_connected_leads(db: Session) -> None:
    a1, a2 = _lead(db, 1, "Aliyev Vali", 1), _lead(db, 2, "Aliyev Vali", 1)
    b1, b2 = _lead(db, 1, "Tursunov Bekzod", 2), _lead(db, 2, "Tursunov Bekzod", 2)
    assert link_duplicates(db, [a2.id]) == 1
    assert _originals(db, a1, a2, b1, b2) == [None, a1.id, None, None]


def test_an_older_lead_imported_later_becomes_the_original(db: Session) -> None:
    second = _lead(db, 5, "Aliyev Vali", 1)
    third = _lead(db, 6, "Aliyev Vali", 1)
    link_duplicates(db)
    first = _lead(db, 1, "Aliyev Vali", 1)
    link_duplicates(db, [first.id])
    assert _originals(db, first, second, third) == [None, first.id, first.id]


def test_corrected_phone_releases_the_leads_that_pointed_to_it(db: Session) -> None:
    first = _lead(db, 1, "Aliyev Vali", 1)
    second, third = _lead(db, 2, "Aliyev Vali", 1), _lead(db, 3, "Aliyev Vali", 1)
    link_duplicates(db)
    first.phones[0].e164 = phone(5)
    db.flush()
    link_duplicates(db, [first.id])
    assert _originals(db, first, second, third) == [None, None, second.id]
