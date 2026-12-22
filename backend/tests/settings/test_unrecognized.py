"""The list "tanilmadi" and the one tap that explains a text (TZ 4.4)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Course, District, Lead, LeadEvent, Operator, SheetEnrollment
from app.models.enums import CitizenOrigin
from tests.factories import (
    make_citizen,
    make_course,
    make_district,
    make_event,
    make_group,
    make_lead,
    make_operator,
    tashkent,
)
from tests.settings.conftest import Page, Trail

EMPTY: dict[str, Any] = {"total": 0, "items": []}


def lead(db: Session, day: int = 22, **values: Any) -> Lead:
    return make_lead(db, received_at=tashkent(f"2026-12-{day:02d}"), **values)


def rows(page: Page, kind: str) -> list[tuple[str, int, str]]:
    """(text, count, last day) in the order of the list."""
    return [
        (item["text"], item["count"], item["last_day"]) for item in page.get("/unrecognized")[kind]["items"]
    ]


def key_of(page: Page, kind: str, text: str) -> str:
    [key] = [item["key"] for item in page.get("/unrecognized")[kind]["items"] if item["text"] == text]
    assert isinstance(key, str)
    return key


# --- Courses ----------------------------------------------------------------------------------------------


def test_nothing_to_show(page: Page, db: Session) -> None:
    make_course(db, "Massaj")
    lead(db, raw_course="massaj kursi", course_id=1)
    db.commit()
    assert page.get("/unrecognized") == {"courses": EMPTY, "districts": EMPTY, "operators": EMPTY}


def test_spellings_of_one_text_are_one_row(page: Page, db: Session) -> None:
    """The most frequent text comes first, the later one of two equally frequent ones before the other."""
    make_course(db, "Massaj")
    for day, text in (
        (20, "Massajchilik"),
        (21, "МАССАЖЧИЛИК"),
        (21, "massajchilik!"),
        (18, "logoped"),
        (19, "ingliz tili"),
        (20, "massaj"),
        (22, None),
        (22, "  "),
    ):
        lead(db, day, raw_course=text)
    db.commit()
    assert rows(page, "courses") == [
        ("МАССАЖЧИЛИК", 3, "2026-12-21"),
        ("ingliz tili", 1, "2026-12-19"),
        ("logoped", 1, "2026-12-18"),
    ]


def test_unknown_part_of_a_field_with_several_courses(page: Page, db: Session) -> None:
    make_course(db, "Massaj")
    lead(db, raw_course="massaj, logoped va bepul kurs", course_id=1)
    lead(db, raw_course="logoped", day=20)
    lead(db, raw_course="bepul kurs")  # names no course at all, so no course could claim it
    db.commit()
    assert rows(page, "courses") == [("logoped", 2, "2026-12-22")]


def test_files_count_too(page: Page, db: Session) -> None:
    """Sheet rows and our own citizens; not people of other centres or rows gone from the latest file."""
    today = tashkent("2026-12-22", "03:00")  # still the 21st in UTC
    for number, (text, is_active) in enumerate((("logoped", True), ("logoped", True), ("defektolog", False))):
        db.add(
            SheetEnrollment(
                row_key=str(number), raw_course=text, is_active=is_active, created_at=tashkent("2026-12-02")
            )
        )
    make_citizen(db, raw_direction="Логопед", created_at=today)
    make_citizen(db, raw_direction="Тарбиячи", is_ours=False)
    make_citizen(db, raw_direction="Энага", is_active=False)
    make_group(db, "G-1", raw_direction="Pedagogika", created_at=today)
    db.commit()
    assert rows(page, "courses") == [("Логопед", 3, "2026-12-22"), ("Pedagogika", 1, "2026-12-22")]


def test_phone_numbers_are_never_shown(page: Page, db: Session) -> None:
    make_course(db, "Massaj")
    lead(db, raw_course="logoped 00 111 22 33")
    lead(db, raw_course="+998 (00) 111-22-44 logoped", raw_district="Olis qishloq, tel: 001112255")
    lead(db, raw_course="00 111 22 66")
    make_event(db, lead(db), raw_actor="Lola 00 111 22 77")
    db.commit()
    assert rows(page, "courses") == [("logoped", 2, "2026-12-22")]
    assert rows(page, "districts") == [("Olis qishloq, tel", 1, "2026-12-22")]
    assert rows(page, "operators") == [("Lola 00 *** ** 77", 1, "2026-12-22")]
    course = page.get("/courses")[0]["id"]
    page.send(
        "POST",
        "/unrecognized/assign",
        {"kind": "course", "key": key_of(page, "courses", "logoped"), "target_id": course},
    )
    db.expire_all()
    # Numbers do not matter in the dictionaries: the clean text explains both leads.
    assert db.scalars(select(Lead.course_id).order_by(Lead.id)).all() == [course, course, None, None]
    assert db.scalars(select(Course.aliases)).one() == ["logoped"]


def test_number_in_any_spelling_belongs_to_no_text(page: Page, db: Session) -> None:
    """Otherwise everybody who has left a number would be a row of their own."""
    make_course(db, "1C Buxgalteriya", aliases=["1C"])
    for text in (
        "bog' 00/111/22/33",
        "bog' (00–111–22–44)",
        "00.111.22.55, bog'",
        "bog'00\\111\\22\\66",
        "bog' 0️⃣0️⃣1️⃣1️⃣1️⃣2️⃣2️⃣7️⃣7️⃣",
        "bog' O0 111 22 88",
        "+998/00/111/22/33",
        "00 111 22 99 1C",  # known, although its digit stands beside the number
        "1C001112200",  # not recognised, but no spelling could help
    ):
        lead(db, raw_course=text)
    db.commit()
    assert rows(page, "courses") == [("bog'", 5, "2026-12-22"), ("bog' O", 1, "2026-12-22")]


def test_texts_of_a_switched_off_course_are_known(page: Page, db: Session) -> None:
    """The owner has decided that the course is not taught any more; nobody has to ask about it again."""
    make_course(db, "Vizaj", is_active=False, aliases=["makiyaj"])
    lead(db, raw_course="makiyaj")
    lead(db, raw_course="logoped")
    db.commit()
    assert rows(page, "courses") == [("logoped", 1, "2026-12-22")]


def test_list_is_cut_but_the_total_is_not(page: Page, db: Session) -> None:
    for number in range(5):
        for _ in range(number + 1):
            lead(db, raw_course=f"yangi soha{'abcde'[number]}")
    # Longer than a spelling may be: prose, not a name.
    db.add(SheetEnrollment(row_key="1", raw_course="juda uzun matn " * 18))
    db.commit()
    answer = page.get("/unrecognized", limit=2)["courses"]
    assert answer["total"] == 5
    assert [item["count"] for item in answer["items"]] == [5, 4]
    assert page.status("GET", "/unrecognized", limit=501) == 422


# --- Districts --------------------------------------------------------------------------------------------


def test_districts(page: Page, db: Session) -> None:
    make_district(db, "Yunusobod")
    make_district(db, "Chilonzor", name_cyr="Чилонзор")
    make_district(db, "Zarafshon", is_active=False)
    for text in (
        "yunusobod tumani",
        "Qo'yliq",
        "қўйлиқ",
        "Chilonzor yoki Yunusobod",  # nobody can tell which one is meant
        "tuman",  # names nothing
        "Zarafshon",
    ):
        lead(db, raw_district=text)
    make_citizen(db, raw_district="Қўйлиқ", created_at=tashkent("2026-12-20"))
    make_citizen(db, raw_district="Нукус", is_ours=False)
    db.commit()
    assert rows(page, "districts") == [
        ("қўйлиқ", 3, "2026-12-22"),
        ("Chilonzor yoki Yunusobod", 1, "2026-12-22"),
    ]


# --- One tap ----------------------------------------------------------------------------------------------


def test_text_becomes_a_spelling(page: Page, db: Session, trail: Trail) -> None:
    course = make_course(db, "Massaj", aliases=["massaj kursi"])
    district = make_district(db, "Chilonzor")
    lead(db, raw_course="Uqalash", raw_district="Qo'yliq")
    lead(db, raw_course="Uqalash kursi")
    db.commit()
    body = {"kind": "course", "key": key_of(page, "courses", "Uqalash"), "target_id": course.id}
    assert page.send("POST", "/unrecognized/assign", body) == {"id": course.id, "name": "Massaj"}
    # Not only this text: the word itself is known now.
    assert page.get("/unrecognized")["courses"] == EMPTY
    assert page.refused("POST", "/unrecognized/assign", body) == (404, "not_found", {})

    body = {"kind": "district", "key": key_of(page, "districts", "Qo'yliq"), "target_id": district.id}
    assert page.send("POST", "/unrecognized/assign", body) == {"id": district.id, "name": "Chilonzor"}

    db.expire_all()
    assert db.scalars(select(Course.aliases)).one() == ["massaj kursi", "Uqalash"]
    assert db.scalars(select(District.aliases)).one() == ["Qo'yliq"]
    # The recalculation has already run.
    leads = db.execute(select(Lead.course_id, Lead.district_id).order_by(Lead.id)).tuples().all()
    assert leads == [(course.id, district.id), (course.id, None)]
    assert page.get("/recalculation")["status"] == "idle"
    assert trail() == [
        (
            "course_updated",
            str(course.id),
            {"name": "Massaj", "changes": {"aliases": {"added": ["Uqalash"], "removed": []}}},
        ),
        (
            "district_updated",
            str(district.id),
            {"name": "Chilonzor", "changes": {"aliases": {"added": ["Qo'yliq"], "removed": []}}},
        ),
    ]


def test_wrong_targets(page: Page, db: Session) -> None:
    make_course(db, "Massaj", is_active=False)
    lead(db, raw_course="uqalash")
    db.commit()
    key = key_of(page, "courses", "uqalash")

    def refusal(**body: Any) -> tuple[int, str, dict[str, Any]]:
        return page.refused(
            "POST", "/unrecognized/assign", {"kind": "course", "key": key, "target_id": 1} | body
        )

    assert refusal() == (409, "not_active", {"name": "Massaj"})
    assert refusal(target_id=999) == (404, "not_found", {})
    assert refusal(kind="district") == (404, "not_found", {})  # the key of a course
    for body in (
        {"kind": "course", "key": key},
        {"kind": "course", "key": key, "target_id": None},
        {"kind": "source", "key": key, "target_id": 1},
        {"kind": "course", "key": "uqalash", "target_id": 1},
    ):
        assert page.status("POST", "/unrecognized/assign", body) == 422


# --- People -----------------------------------------------------------------------------------------------


@pytest.fixture
def work(db: Session) -> Lead:
    """Comments of known and unknown people under one lead."""
    make_operator(db, "Aziza", telegram_id=7000000001)
    one = lead(db, 1)
    for name, id_, day in (
        ("Aziza", "7000000001", 3),
        ("Sardor", "7000000002", 3),
        ("Sardor Call", "7000000002", 5),  # the same person under a new name
        ("Sardor", "7000000003", 4),  # a namesake
        ("@Lola_Call", None, 6),
        ("@lola_call", None, 7),
        ("TA lidlar", "channel1000000002", 8),  # written in the name of the group
        ("🌸", "7000000005", 9),
        (None, "7000000006", 2),
        ("🌸🌸", None, 9),  # nothing to recognise anybody by
        (None, None, 9),
    ):
        make_event(db, one, occurred_at=tashkent(f"2026-12-{day:02d}"), raw_actor=name, raw_actor_id=id_)
    db.commit()
    return one


def names(db: Session) -> dict[str | None, str]:
    """Name in the source -> operator, for all recognised events."""
    db.expire_all()
    query = select(LeadEvent.raw_actor, Operator.display_name).join(
        Operator, Operator.id == LeadEvent.operator_id
    )
    return dict(db.execute(query).tuples().all())


def test_unknown_people(page: Page, work: Lead) -> None:
    """One row per Telegram account under its latest name; without an id the name is all there is."""
    assert rows(page, "operators") == [
        ("@lola_call", 2, "2026-12-07"),
        ("Sardor Call", 2, "2026-12-05"),
        ("🌸", 1, "2026-12-09"),
        ("TA lidlar", 1, "2026-12-08"),
        ("Sardor", 1, "2026-12-04"),
        ("7000000006", 1, "2026-12-02"),
    ]


def test_new_operator_from_a_person(page: Page, db: Session, work: Lead, trail: Trail) -> None:
    def create(text: str, **body: Any) -> Any:
        key = key_of(page, "operators", text)
        return page.send("POST", "/unrecognized/assign", {"kind": "operator", "key": key, **body})

    assert create("Sardor Call")["name"] == "Sardor Call"
    assert create("@lola_call", display_name="Lola")["name"] == "Lola"
    assert create("TA lidlar", display_name="Rahbar")["name"] == "Rahbar"
    # The names are taken now, and one of them is no name at all.
    key = key_of(page, "operators", "🌸")
    refusal = page.refused("POST", "/unrecognized/assign", {"kind": "operator", "key": key})
    assert refusal == (422, "spelling_unreadable", {"spelling": "🌸"})
    assert create("🌸", display_name="Gul")["name"] == "Gul"

    marks = {
        row["display_name"]: (row["telegram_id"], row["telegram_username"], row["aliases"])
        for row in page.get("/operators")
    }
    assert marks == {
        "Aziza": (7000000001, None, []),
        "Gul": (7000000005, None, []),
        "Lola": (None, "lola_call", []),
        "Rahbar": (None, None, ["TA lidlar"]),
        "Sardor Call": (7000000002, None, []),
    }
    assert names(db) == {
        "Aziza": "Aziza",
        "Sardor": "Sardor Call",  # by the id, whatever name was used
        "Sardor Call": "Sardor Call",
        "@Lola_Call": "Lola",
        "@lola_call": "Lola",
        "TA lidlar": "Rahbar",
        "🌸": "Gul",
    }
    assert [text for text, _, _ in rows(page, "operators")] == ["Sardor", "7000000006"]
    assert [action for action, _, _ in trail()] == ["operator_created"] * 4


def test_name_with_a_phone_number(page: Page, db: Session) -> None:
    """Everybody can read the names of operators. The one in Telegram is still needed for recognition."""
    for number, name in enumerate(("Lola  +998 00 111 22 77", "Lola 00 111 22 66", "Sardor " + "oka" * 50)):
        make_event(db, lead(db), raw_actor=name, raw_actor_id=["7000000001", None, None][number])
    db.commit()
    for _ in range(3):
        key = page.get("/unrecognized")["operators"]["items"][0]["key"]
        page.send("POST", "/unrecognized/assign", {"kind": "operator", "key": key})
    assert page.get("/unrecognized")["operators"] == EMPTY
    assert [(row["display_name"], row["aliases"]) for row in page.get("/operators")] == [
        ("Lola +998 00 *** ** 77", []),
        ("Lola 00 *** ** 66", ["Lola 00 111 22 66"]),
        ("Sardor " + "oka" * 37 + "ok", ["Sardor " + "oka" * 50]),
    ]


def test_person_is_an_operator_whom_we_know(page: Page, db: Session, work: Lead) -> None:
    """The best free mark is used: the id, then the username, then the name of a second account."""
    sardor = make_operator(db, "Sardor aka")
    db.commit()

    def link(text: str) -> Any:
        key = key_of(page, "operators", text)
        page.send("POST", "/unrecognized/assign", {"kind": "operator", "key": key, "target_id": sardor.id})
        [row] = [row for row in page.get("/operators") if row["id"] == sardor.id]
        return row["telegram_id"], row["telegram_username"], row["aliases"]

    assert link("Sardor Call") == (7000000002, None, [])
    assert link("@lola_call") == (7000000002, "lola_call", [])
    assert link("Sardor") == (7000000002, "lola_call", ["Sardor"])
    refusal = page.refused(
        "POST",
        "/unrecognized/assign",
        {"kind": "operator", "key": key_of(page, "operators", "7000000006"), "target_id": sardor.id},
    )
    assert refusal == (409, "operator_has_account", {"name": "Sardor aka"})
    assert set(names(db).values()) == {"Aziza", "Sardor aka"}


def test_name_of_another_operator_is_refused(page: Page, db: Session, work: Lead) -> None:
    aziza = db.scalars(select(Operator)).one()
    db.execute(update(Operator).values(aliases=["TA lidlar kanali"]))
    db.commit()
    body = {"kind": "operator", "key": key_of(page, "operators", "🌸"), "display_name": "ta lidlar kanali"}
    taken = {"spelling": "ta lidlar kanali", "id": aziza.id, "name": "Aziza", "is_active": True}
    assert page.refused("POST", "/unrecognized/assign", body) == (409, "spelling_taken", taken)


def test_attendance_students_ask_through_their_group(page: Page, db: Session) -> None:
    group = make_group(db, "G-1", raw_direction="Уқалаш")
    make_citizen(db, raw_direction="Уқалаш", group_id=group.id, origin=CitizenOrigin.ATTENDANCE)
    db.commit()
    [item] = page.get("/unrecognized")["courses"]["items"]
    assert (item["text"], item["count"]) == ("Уқалаш", 2)
    assert date.fromisoformat(item["last_day"]) >= date(2026, 12, 21)
