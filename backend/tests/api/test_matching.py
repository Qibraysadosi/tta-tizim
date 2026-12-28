"""The table "is this person in the voucher system?" (TZ 4.6)."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.models import SheetEnrollment
from app.services.app_settings import save_section
from app.services.normalize import parse_name
from tests.api.conftest import Panel
from tests.api.world import World, refresh
from tests.factories import make_citizen, make_lead, phone, tashkent


def _ids(panel: Panel, **params: Any) -> list[int]:
    return [row["id"] for row in panel.get("/matching", **params)["items"]]


def test_answers_of_a_period(rahbar: Panel, world: World) -> None:
    page = rahbar.get("/matching")
    assert (page["total"], page["page"], page["page_size"]) == (7, 1, 50)
    assert page["counts"] == {
        "total": 7,
        "several": 0,
        "found": 4,  # dilnoza, vali, again, nodira
        "not_found": 3,
        "to_check": 1,  # nodira: another surname
        "rules": {"Q1": 3, "Q2a": 0, "Q2b": 0, "Q3": 1},
    }
    answers = {
        row["id"]: (
            row["match"]["is_found"],
            row["match"]["to_check"],
            row["match"]["rule"],
            row["match"]["reason"],
        )
        for row in page["items"]
    }
    assert answers == {
        world.bek: (False, False, None, "only_phone"),
        world.nodira: (True, True, "Q3", None),
        world.jasur: (False, False, None, "not_listed"),
        world.malika_lead: (False, False, None, "not_recent"),
        world.again: (True, False, "Q1", None),
        world.vali: (True, False, "Q1", None),
        world.dilnoza: (True, False, "Q1", None),
    }


def test_the_dates_and_switches_of_the_rules(db: Session, rahbar: Panel, world: World) -> None:
    """The explanations on the page name the dates that the owner has set."""
    usual = {
        "added_since": "2026-08-01",
        "voucher_since": "2026-07-15",
        "q3_enabled": True,
        "q3_only_incomplete": False,
    }
    assert rahbar.get("/matching")["rules"] == usual
    assert rahbar.get(f"/leads/{world.vali}")["rules"] == usual
    save_section(db, "matching", {"added_since": "2026-10-01", "q3_enabled": False})
    db.commit()
    changed = {**usual, "added_since": "2026-10-01", "q3_enabled": False}
    assert rahbar.get("/matching", subject="sheet")["rules"] == changed
    assert rahbar.get(f"/leads/{world.vali}")["rules"] == changed


def test_several_candidates_are_counted_apart(db: Session, rahbar: Panel, world: World) -> None:
    """Found and not marked for checking, but one of two namesakes: that is no certain "bor"."""
    for name in ("Алиева Гули", "Алиева Гули"):
        make_citizen(db, name, course_id=world.massaj)
    make_lead(db, "Aliyeva Guli", received_at=tashkent("2026-12-22", "13:00"), course_id=world.massaj)
    refresh(db)
    counts = rahbar.get("/matching", course_id=world.massaj)["counts"]
    # dilnoza, nodira (to be checked), guli (one of two); malika is not there
    assert (counts["total"], counts["found"], counts["to_check"], counts["several"]) == (4, 3, 1, 1)


def test_a_line_of_the_table(rahbar: Panel, world: World) -> None:
    (row,) = rahbar.get("/matching", result="check")["items"]
    match = row.pop("match")
    assert row == {
        "id": world.nodira,
        "received_at": "2026-12-22T06:30:00Z",
        "place": None,
        "full_name": "Rahimova Nodira",
        "raw_name": "Rahimova Nodira",
        "phones": [phone(6)],
        "courses": [{"id": world.massaj, "name": "Massaj"}],
        "raw_course": None,
    }
    assert match["flags"] == ["tekshirib_koring"]
    assert (match["citizen"]["full_name"], match["citizen"]["voucher_on"]) == (
        "Sodiqova Nodira",
        "2026-09-01",
    )


def test_filters(rahbar: Panel, world: World) -> None:
    w = world
    assert _ids(rahbar, result="found") == [w.nodira, w.again, w.vali, w.dilnoza]
    assert _ids(rahbar, result="not_found") == [w.bek, w.jasur, w.malika_lead]
    assert _ids(rahbar, rule="Q3") == [w.nodira]
    assert _ids(rahbar, rule=["Q1", "Q3"], course_id=w.massaj) == [w.nodira, w.dilnoza]
    assert _ids(rahbar, rule="Q3", result="not_found") == []
    assert _ids(rahbar, q="дилноза") == [w.again, w.dilnoza]
    assert _ids(rahbar, q="0000007") == [w.bek]
    assert _ids(rahbar, result="found", page_size=3, page=2) == [w.dilnoza]
    assert rahbar.status("/matching", rule="Q4") == rahbar.status("/matching", result="bor") == 422


def test_counts_do_not_follow_the_chosen_answer(rahbar: Panel, world: World) -> None:
    """They stand on the buttons that choose it."""
    everybody = rahbar.get("/matching")["counts"]
    page = rahbar.get("/matching", result="check", rule="Q3")
    assert (page["total"], page["counts"]) == (1, everybody)
    counts = rahbar.get("/matching", q="dilnoza", result="not_found")["counts"]
    assert (counts["total"], counts["found"], counts["not_found"]) == (2, 2, 0)


def test_without_a_voucher_list_there_are_no_answers(db: Session, rahbar: Panel) -> None:
    lead = make_lead(db)
    refresh(db)
    page = rahbar.get("/matching")
    assert [(row["id"], row["match"]) for row in page["items"]] == [(lead.id, None)]
    unknown = dict.fromkeys(("found", "not_found", "to_check", "several", "rules"))
    assert page["counts"] == {"total": 1, **unknown}
    for params in ({"result": "found"}, {"result": "not_found"}, {"result": "check"}, {"rule": "Q1"}):
        assert rahbar.get("/matching", **params)["total"] == 0


# ------------------------------------------------------------------------------ the sheet of enrolled people
@pytest.fixture
def sheet(db: Session, world: World) -> dict[str, int]:
    """Rows of "Kursga yozilganlar", in the order of the file; the last one is gone from the latest upload."""

    def row(key: str, name: str, number: int, **values: Any) -> int:
        parsed = parse_name(name)
        enrolled = SheetEnrollment(
            row_key=key,
            raw_name=name,
            full_name=parsed.full_name,
            name_key=parsed.key,
            name_level=parsed.level,
            row_number=number,
            **values,
        )
        db.add(enrolled)
        db.flush()
        return enrolled.id

    rows = {
        "nobody": row("a", "Ergashev Olim", 7, sheet_name="Bahor", raw_phone="00 12", raw_course="haydovchi"),
        "nodira": row("b", "Nodira", 3, sheet_name="Avgust", phones=[phone(30)], course_id=world.massaj),
        "dilnoza": row(
            "c",
            "Karimova Dilnoza",
            2,
            sheet_name="Avgust",
            phones=[phone(1), phone(31)],
            course_id=world.smm,
            extra_course_ids=[world.massaj],
            voucher_note="vaucheri bor, 00 000 00 32",
        ),
    }
    row("d", "Eskiyev Eldor", 1, is_active=False)
    refresh(db)
    return rows


def test_rows_of_the_sheet(rahbar: Panel, world: World, sheet: dict[str, int]) -> None:
    page = rahbar.get("/matching", subject="sheet")
    assert [row["id"] for row in page["items"]] == [sheet["dilnoza"], sheet["nodira"], sheet["nobody"]]
    assert page["counts"] == {
        "total": 3,
        "found": 2,
        "not_found": 1,
        "to_check": 1,
        "several": 0,
        "rules": {"Q1": 1, "Q2a": 0, "Q2b": 0, "Q3": 1},
    }
    # Nodira gave no surname and has another phone: her first name and the course alone prove little.
    assert [row["match"]["to_check"] for row in page["items"]] == [False, True, False]
    first = page["items"][0]
    assert (first["received_at"], first["match"]["is_found"]) == (None, True)
    assert first["place"] == {"sheet_name": "Avgust", "row_number": 2, "note": "vaucheri bor, 00 000 00 32"}
    assert first["phones"] == [phone(1), phone(31)]
    assert [course["name"] for course in first["courses"]] == ["SMM", "Massaj"]
    last = page["items"][2]
    assert (last["phones"], last["courses"], last["raw_course"]) == (["00 12"], [], "haydovchi")


def test_filters_of_the_sheet(rahbar: Panel, world: World, sheet: dict[str, int]) -> None:
    def ids(**params: Any) -> list[int]:
        return _ids(rahbar, subject="sheet", **params)

    assert ids(result="not_found") == [sheet["nobody"]]
    assert ids(course_id=world.massaj) == [sheet["nodira"]]
    assert ids(course_id=[0, world.smm]) == [sheet["dilnoza"], sheet["nobody"]]
    assert ids(q="ergash") == [sheet["nobody"]]
    assert ids(q="0000031") == [sheet["dilnoza"]]
    assert ids(q="eskiyev") == []
    # the sheet has neither dates nor districts, sources or operators
    unrelated = {"from_": "2026-01-01", "to": "2026-01-02", "district_id": 999, "operator_id": 999}
    assert len(ids(**unrelated)) == 3
