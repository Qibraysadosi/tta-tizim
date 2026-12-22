"""Courses, districts, operators and the names of the centre: what may be changed, and what is refused."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.db.seed import SeedReport, ensure_defaults
from app.models import AuditLog, Course, District, Operator, Organization, User
from app.models.enums import Role
from app.schemas.dictionaries import OperatorCreate
from app.services import recalculate
from app.services.dictionary_admin import create_operator, wait_for_other_edits
from app.services.recalculate import Change
from tests.auth.helpers import bearer
from tests.factories import make_course, make_district, make_lead, make_operator, make_user
from tests.settings.conftest import Page, Trail, postgres

GENERIC = "Samarqand viloyati (tuman ko'rsatilmagan)"


@pytest.fixture(autouse=True)
def started(monkeypatch: pytest.MonkeyPatch) -> list[set[Change]]:
    """What every recalculation was about; nothing is computed."""
    runs: list[set[Change]] = []
    monkeypatch.setattr(recalculate, "recompute", lambda _db, changes: runs.append(set(changes)))
    return runs


# --- Courses ----------------------------------------------------------------------------------------------


def test_courses_in_use_come_first(page: Page, db: Session) -> None:
    make_course(db, "Vizaj", sort_order=5, is_active=False)
    make_course(db, "SMM", sort_order=30)
    make_course(db, "Massaj", sort_order=20, aliases=["uqalash"])
    make_course(db, "Buxgalteriya", sort_order=20)
    db.commit()
    courses = page.get("/courses")
    assert [course["name"] for course in courses] == ["Buxgalteriya", "Massaj", "SMM", "Vizaj"]
    massage = db.scalars(select(Course).where(Course.name == "Massaj")).one()
    assert courses[1] == {
        "id": massage.id,
        "name": "Massaj",
        "aliases": ["uqalash"],
        "sort_order": 20,
        "is_active": True,
    }


def test_new_course(page: Page, db: Session, trail: Trail, started: list[set[Change]]) -> None:
    make_course(db, "Massaj", sort_order=20)
    db.commit()
    course = page.send(
        "POST", "/courses", {"name": "  Sun'iy intellekt ", "aliases": ["AI", "СИ", "AI"]}, status=201
    )
    assert course == {
        "id": course["id"],
        "name": "Sun'iy intellekt",
        "aliases": ["AI", "СИ"],
        "sort_order": 30,
        "is_active": True,
    }
    stored = db.get(Course, course["id"])
    assert stored
    assert stored.code == "suniy-intellekt"
    assert started == [{Change.COURSES}]
    values = {
        "name": "Sun'iy intellekt",
        "aliases": ["AI", "СИ"],
        "sort_order": 30,
        "is_active": True,
        "code": "suniy-intellekt",
    }
    assert trail() == [("course_created", str(course["id"]), {"name": "Sun'iy intellekt", "values": values})]


def test_code_of_a_new_course_is_free(page: Page, db: Session) -> None:
    """The seeded course "SMM" keeps its code when it gets another name; a second "SMM" needs its own."""
    first = make_course(db, "SMM", code="smm")
    db.commit()
    page.send("PATCH", f"/courses/{first.id}", {"name": "Target", "aliases": []})
    page.send("PATCH", f"/courses/{first.id}", {"aliases": []})
    second = page.send("POST", "/courses", {"name": "SMM", "sort_order": 3}, status=201)
    assert second["sort_order"] == 3
    codes = dict(db.execute(select(Course.name, Course.code)).tuples().all())
    assert codes == {"Target": "smm", "SMM": "smm-2"}
    long_name = page.send("POST", "/courses", {"name": "Veb-dasturlash " * 7}, status=201)
    code = db.scalars(select(Course.code).where(Course.id == long_name["id"])).one()
    assert code == "veb-dasturlash-veb-dasturlash-veb-d"


def test_change_is_written_as_a_difference(
    page: Page, db: Session, trail: Trail, started: list[set[Change]]
) -> None:
    course = make_course(db, "Massaj", aliases=["uqalash", "masaj"])
    db.commit()
    answer = page.send("PATCH", f"/courses/{course.id}", {"aliases": ["uqalash", "massajj"], "sort_order": 4})
    assert (answer["aliases"], answer["sort_order"], answer["name"]) == (["uqalash", "massajj"], 4, "Massaj")
    assert started == [{Change.COURSES}]
    changes = {
        "aliases": {"added": ["massajj"], "removed": ["masaj"]},
        "sort_order": {"from": 0, "to": 4},
    }
    assert trail() == [("course_updated", str(course.id), {"name": "Massaj", "changes": changes})]
    line = db.scalars(select(AuditLog)).one()
    assert (line.user_id, line.object_type) == (page.admin.id, "course")


@pytest.mark.parametrize(
    ("body", "is_noted", "is_recalculated"),
    [
        ({"sort_order": 7}, True, False),
        ({"is_active": False}, True, True),
        ({"name": "Massaj", "aliases": ["uqalash"], "sort_order": None}, False, False),
        ({}, False, False),
    ],
)
def test_only_what_matters_is_recalculated(
    page: Page,
    db: Session,
    trail: Trail,
    started: list[set[Change]],
    body: dict[str, Any],
    is_noted: bool,
    is_recalculated: bool,
) -> None:
    course = make_course(db, "Massaj", aliases=["uqalash"])
    db.commit()
    page.send("PATCH", f"/courses/{course.id}", body)
    assert (len(trail()), len(started)) == (is_noted, is_recalculated)


def test_renamed_course_stays_known_by_its_former_name(page: Page, db: Session) -> None:
    """Hundreds of leads say "Massaj": without the old name all of them would lose their course."""
    course = make_course(db, "Massaj", aliases=["uqalash"])
    db.commit()
    path = f"/courses/{course.id}"
    assert page.send("PATCH", path, {"name": "Davolovchi massaj"})["aliases"] == ["uqalash", "Massaj"]
    # The same name in other letters needs no spelling of its own: texts are compared without them.
    assert page.send("PATCH", path, {"name": "ДАВОЛОВЧИ МАССАЖ"})["aliases"] == ["uqalash", "Massaj"]
    renamed = page.send("PATCH", path, {"name": "Klassik massaj", "aliases": ["uqalash"]})
    assert renamed["aliases"] == ["uqalash", "ДАВОЛОВЧИ МАССАЖ"]
    # It is only a precaution, not a rule: afterwards the list can be anything.
    assert page.send("PATCH", path, {"aliases": []})["aliases"] == []


def test_spelling_of_another_course_is_refused(
    page: Page, db: Session, trail: Trail, started: list[set[Change]]
) -> None:
    massage = make_course(db, "Massaj", aliases=["uqalash"])
    beauty = make_course(db, "Vizaj")
    db.commit()
    taken = {"id": massage.id, "name": "Massaj", "is_active": True}
    # Alphabet and case do not matter, because the dictionaries do not see them either.
    for body, spelling in (({"aliases": ["makiyaj", "УҚАЛАШ"]}, "УҚАЛАШ"), ({"name": "massaj"}, "massaj")):
        refusal = page.refused("PATCH", f"/courses/{beauty.id}", body)
        assert refusal == (409, "spelling_taken", {"spelling": spelling, **taken})
    refusal = page.refused("POST", "/courses", {"name": "Yangi", "aliases": ["Uqalash!"]})
    assert refusal == (409, "spelling_taken", {"spelling": "Uqalash!", **taken})
    assert (trail(), started) == ([], [])
    assert [course["name"] for course in page.get("/courses")] == ["Massaj", "Vizaj"]


def test_two_courses_can_be_put_together(page: Page, db: Session) -> None:
    """A course that was entered twice cannot be deleted. It is switched off, and the other one takes over
    its spellings; from then on it cannot come back."""
    wrong = make_course(db, "Mobilagrafiya", aliases=["mobilograf"])
    right = make_course(db, "Videomontaj")
    db.commit()
    page.send("PATCH", f"/courses/{wrong.id}", {"is_active": False})
    merged = page.send("PATCH", f"/courses/{right.id}", {"aliases": ["Mobilagrafiya", "mobilograf"]})
    assert merged["aliases"] == ["Mobilagrafiya", "mobilograf"]
    refusal = page.refused("PATCH", f"/courses/{wrong.id}", {"is_active": True})
    taken = {"id": right.id, "name": "Videomontaj", "is_active": True}
    assert refusal == (409, "spelling_taken", {"spelling": "Mobilagrafiya", **taken})
    page.send("PATCH", f"/courses/{wrong.id}", {"name": "Eski kurs", "aliases": []})
    page.send("PATCH", f"/courses/{wrong.id}", {"aliases": [], "is_active": True})


def test_switched_off_course_is_not_entered_a_second_time(page: Page, db: Session) -> None:
    course = make_course(db, "Vizaj", is_active=False)
    other = make_course(db, "Massaj")
    db.commit()
    taken = {"spelling": "VIZAJ", "id": course.id, "name": "Vizaj", "is_active": False}
    assert page.refused("POST", "/courses", {"name": "VIZAJ"}) == (409, "spelling_taken", taken)
    assert page.refused("PATCH", f"/courses/{other.id}", {"name": "VIZAJ"}) == (409, "spelling_taken", taken)
    # What is switched off competes with nobody, so it may be prepared freely.
    page.send("PATCH", f"/courses/{course.id}", {"aliases": ["massaj"]})


@pytest.mark.parametrize("text", ["!!!", "—", "🌸"])
def test_unreadable_spelling(page: Page, db: Session, text: str) -> None:
    course = make_course(db, "Massaj")
    db.commit()
    refusal = (422, "spelling_unreadable", {"spelling": text})
    assert page.refused("PATCH", f"/courses/{course.id}", {"aliases": ["uqalash", text]}) == refusal
    assert page.refused("POST", "/courses", {"name": text}) == refusal


@pytest.mark.parametrize(
    "body",
    [
        {"name": "  "},
        {"name": "a" * 121},
        {"name": "Massaj\nkursi"},
        {"aliases": [""]},
        {"aliases": ["a" * 256]},
        {"aliases": "uqalash"},
        {"sort_order": -1},
        {"is_active": "balki"},
        {"alias": ["uqalash"]},
    ],
)
def test_malformed_requests(page: Page, db: Session, body: dict[str, Any]) -> None:
    course = make_course(db, "Massaj")
    db.commit()
    assert page.status("PATCH", f"/courses/{course.id}", body) == 422
    assert page.status("POST", "/courses", {"name": "Yangi"} | body) == 422


@pytest.mark.parametrize("path", ["/courses/999", "/districts/999", "/operators/999", "/organizations/999"])
def test_unknown_entry(page: Page, path: str) -> None:
    assert page.refused("PATCH", path, {}) == (404, "not_found", {})


# --- Districts --------------------------------------------------------------------------------------------


def test_new_district(page: Page, db: Session, trail: Trail, started: list[set[Change]]) -> None:
    make_district(db, "Yunusobod", sort_order=101)
    db.commit()
    body = {"name": "Yangi Toshkent", "name_cyr": "Янги Тошкент", "region": "Toshkent shahri"}
    district = page.send("POST", "/districts", body, status=201)
    assert district == {
        "id": district["id"],
        **body,
        "aliases": [],
        "sort_order": 111,
        "is_active": True,
        "is_generic": False,
    }
    stored = db.get(District, district["id"])
    assert stored
    assert stored.code == "toshkent-shahri-yangi-toshkent"
    assert started == [{Change.DISTRICTS}]
    assert [action for action, _, _ in trail()] == ["district_created"]
    assert [row["name"] for row in page.get("/districts")] == ["Yunusobod", "Yangi Toshkent"]


def test_changes_of_a_district(page: Page, db: Session, started: list[set[Change]]) -> None:
    district = make_district(db, "Sergeli", name_cyr="Сергели", aliases=["Sergeli tumani"])
    db.commit()
    path = f"/districts/{district.id}"
    assert page.send("PATCH", path, {"region": "Toshkent"})["region"] == "Toshkent"
    assert started == []  # only a heading in the lists
    renamed = page.send("PATCH", path, {"name": "Sirg'ali", "name_cyr": "Сирғали"})
    assert renamed["aliases"] == ["Sergeli tumani", "Sergeli", "Сергели"]
    assert started == [{Change.DISTRICTS}]
    assert page.send("PATCH", path, {"name_cyr": ""})["aliases"][-1] == "Сергели"


def test_two_regions_cannot_have_the_same_district(page: Page, db: Session) -> None:
    """The text "Yangiobod" would not be recognised at all any more, so the name has to say more."""
    first = make_district(db, "Yangiobod", region="Jizzax viloyati")
    db.commit()
    taken = {"spelling": "Yangiobod", "id": first.id, "name": "Yangiobod", "is_active": True}
    body = {"name": "Yangiobod", "region": "Sirdaryo viloyati"}
    assert page.refused("POST", "/districts", body) == (409, "spelling_taken", taken)
    page.send("POST", "/districts", body | {"name": "Yangiobod (Sirdaryo)"}, status=201)


def test_generic_entry_keeps_its_words(page: Page, db: Session) -> None:
    generic = make_district(db, GENERIC, region="Samarqand viloyati", aliases=["Samarqand"])
    db.commit()
    assert page.get("/districts")[0]["is_generic"] is True
    path = f"/districts/{generic.id}"
    refusal = (409, "district_is_generic", {"words": "ko'rsatilmagan"})
    assert page.refused("PATCH", path, {"name": "Samarqand viloyati"}) == refusal
    page.send("PATCH", path, {"aliases": ["Samarqand", "Самарканд"], "name": GENERIC.upper().lower()})


# --- Operators --------------------------------------------------------------------------------------------


def test_new_operator(page: Page, db: Session, started: list[set[Change]], trail: Trail) -> None:
    account = {"telegram_username": "https://t.me/Aziza_Call", "telegram_id": 7000000001}
    body = {"display_name": "Aziza", **account}
    operator = page.send("POST", "/operators", body, status=201)
    assert operator == {
        "id": operator["id"],
        "display_name": "Aziza",
        "telegram_username": "aziza_call",
        "telegram_id": 7000000001,
        "aliases": [],
        "counts_in_reports": True,
        "is_active": True,
        "has_account": False,
    }
    assert page.get("/operators") == [operator]
    assert started == [{Change.OPERATORS}]
    [(action, _, detail)] = trail()
    assert (action, detail["values"]["telegram_id"]) == ("operator_created", 7000000001)


def test_telegram_account_belongs_to_one_operator(page: Page, db: Session) -> None:
    aziza = make_operator(db, "Aziza", telegram_id=7000000001, telegram_username="aziza_call")
    sardor = make_operator(db, "Sardor")
    db.commit()
    owner = {"id": aziza.id, "name": "Aziza"}
    path = f"/operators/{sardor.id}"
    for body, code in (
        ({"telegram_id": 7000000001}, "telegram_id_taken"),
        ({"telegram_username": "@Aziza_call"}, "telegram_username_taken"),
    ):
        assert page.refused("PATCH", path, body) == (409, code, owner)
        assert page.refused("POST", "/operators", {"display_name": "Lola"} | body) == (409, code, owner)
    # Null takes the account away; then somebody else may have it.
    freed = page.send("PATCH", f"/operators/{aziza.id}", {"telegram_id": None, "telegram_username": None})
    assert (freed["telegram_id"], freed["telegram_username"]) == (None, None)
    changed = page.send("PATCH", path, {"telegram_id": 7000000001, "telegram_username": "aziza_call"})
    assert (changed["telegram_id"], changed["telegram_username"]) == (7000000001, "aziza_call")


def test_names_of_operators_are_unique_even_after_they_left(page: Page, db: Session) -> None:
    left = make_operator(db, "Aziza", aliases=["Aziza xonim"], is_active=False)
    db.commit()
    taken = {"id": left.id, "name": "Aziza", "is_active": False}
    refusal = page.refused("POST", "/operators", {"display_name": "Азиза хоним"})
    assert refusal == (409, "spelling_taken", {"spelling": "Азиза хоним", **taken})


@pytest.mark.parametrize("username", ["aziza call", "@", "t.me/aziza", "a" * 33])
def test_malformed_username(page: Page, username: str) -> None:
    body = {"display_name": "Aziza", "telegram_username": username}
    assert page.status("POST", "/operators", body) == 422


def test_what_an_operator_changes(page: Page, db: Session, started: list[set[Change]]) -> None:
    operator = make_operator(db, "Aziza")
    db.commit()
    path = f"/operators/{operator.id}"
    assert page.send("PATCH", path, {"display_name": "Aziza Karimova"})["aliases"] == ["Aziza"]
    assert page.send("PATCH", path, {"counts_in_reports": False})["counts_in_reports"] is False
    assert started == [{Change.OPERATORS}] * 2
    # The work of somebody who has left stays in the reports: there is nothing to compute.
    assert page.send("PATCH", path, {"is_active": False})["is_active"] is False
    assert len(started) == 2


def test_operator_who_left_cannot_open_the_panel(
    page: Page, client: TestClient, db: Session, trail: Trail
) -> None:
    aziza, sardor = make_operator(db, "Aziza"), make_operator(db, "Sardor")
    own = make_user(db, Role.OPERATOR, operator_id=aziza.id, login="aziza")
    manager = make_user(db, Role.RAHBAR, operator_id=aziza.id, login="rahbar")
    colleague = make_user(db, Role.OPERATOR, operator_id=sardor.id, login="sardor")
    db.commit()
    headers = {user.login: bearer(user) for user in (own, manager, colleague)}
    assert [row["has_account"] for row in page.get("/operators")] == [True, True]

    path = f"/operators/{aziza.id}"
    assert page.send("PATCH", path, {"display_name": "Aziza K."})["has_account"] is True
    assert page.send("PATCH", path, {"is_active": False})["has_account"] is False
    answers = {login: client.get("/api/auth/me", headers=header) for login, header in headers.items()}
    assert {login: answer.status_code for login, answer in answers.items()} == {
        "aziza": 401,
        "rahbar": 200,
        "sardor": 200,
    }
    assert [action for action, _, _ in trail()] == ["operator_updated", "user_updated", "operator_updated"]

    # Coming back does not open the account by itself.
    assert page.send("PATCH", path, {"is_active": True})["has_account"] is False
    db.expire_all()
    assert db.scalars(select(User.login).where(User.is_active).order_by(User.login)).all() == [
        page.admin.login,
        "rahbar",
        "sardor",
    ]


# --- The centre itself ------------------------------------------------------------------------------------


def test_names_of_the_centre(page: Page, db: Session, trail: Trail, started: list[set[Change]]) -> None:
    ensure_defaults(db)
    db.commit()
    [centre] = page.get("/organizations")
    assert (centre["name"], centre["short_name"]) == ("Toshkent ta'lim akademiyasi", "TTA")
    aliases = [*centre["aliases"], "Xalqaro biznes va IT akademiyasi"]
    changed = page.send("PATCH", f"/organizations/{centre['id']}", {"aliases": aliases})
    assert changed == centre | {"aliases": aliases}
    assert started == [{Change.INSTITUTIONS}]
    [(action, _, detail)] = trail()
    assert action == "organization_updated"
    assert detail["changes"] == {
        "aliases": {"added": ["Xalqaro biznes va IT akademiyasi"], "removed": []},
    }


def test_several_organizations_may_share_a_spelling_but_not_the_name(page: Page, db: Session) -> None:
    """Whatever has any of the names is ours, so they do not compete."""
    for name, short in (("Birinchi markaz", "BM"), ("Ikkinchi markaz", "IM")):
        db.add(Organization(name=name, short_name=short, aliases=["Markaz"]))
    db.commit()
    first, second = page.get("/organizations")
    path = f"/organizations/{second['id']}"
    assert page.send("PATCH", path, {"aliases": ["Markaz", "BM"]})["aliases"] == ["Markaz", "BM"]
    taken = {"spelling": "Birinchi markaz", "id": first["id"], "name": "Birinchi markaz", "is_active": True}
    assert page.refused("PATCH", path, {"name": "Birinchi markaz"}) == (409, "spelling_taken", taken)


# --- Two edits at the same moment -------------------------------------------------------------------------


@postgres
def test_double_tap_on_add(page: Page, session_factory: sessionmaker[Session]) -> None:
    """Two operators of the same name would both not be recognised any more."""
    with session_factory() as first, ThreadPoolExecutor(1) as thread:
        wait_for_other_edits(first)
        second = thread.submit(page.refused, "POST", "/operators", {"display_name": "Aziza"})
        time.sleep(0.3)
        assert not second.done()
        aziza = create_operator(first, OperatorCreate(display_name="Aziza"))
        first.commit()
        taken = {"spelling": "Aziza", "id": aziza.id, "name": "Aziza", "is_active": True}
        assert second.result(30) == (409, "spelling_taken", taken)


@postgres
def test_two_quick_taps_for_one_course(
    page: Page, db: Session, session_factory: sessionmaker[Session]
) -> None:
    course = make_course(db, "Massaj")
    for text in ("uqalash", "hijoma"):
        make_lead(db, raw_course=text)
    db.commit()
    keys = [item["key"] for item in page.get("/unrecognized")["courses"]["items"]]
    with session_factory() as other, ThreadPoolExecutor(2) as threads:
        wait_for_other_edits(other)
        taps = [
            threads.submit(
                page.send,
                "POST",
                "/unrecognized/assign",
                {"kind": "course", "key": key, "target_id": course.id},
            )
            for key in keys
        ]
        time.sleep(0.3)
        assert [tap.done() for tap in taps] == [False, False]
        other.commit()
        for tap in taps:
            tap.result(30)
    db.expire_all()
    assert sorted(course.aliases) == ["hijoma", "uqalash"]


# --- The seeder leaves the owner's changes alone ----------------------------------------------------------


def test_restart_does_not_bring_back_what_the_owner_changed(page: Page, db: Session) -> None:
    ensure_defaults(db)
    db.commit()
    courses = {row["name"]: row["id"] for row in page.get("/courses")}
    districts = {row["name"]: row["id"] for row in page.get("/districts")}
    page.send("PATCH", f"/courses/{courses['Vizaj']}", {"is_active": False})
    page.send("PATCH", f"/courses/{courses['SMM']}", {"name": "Target", "aliases": ["smm"]})
    page.send("PATCH", f"/districts/{districts['Yunusobod']}", {"is_active": False, "aliases": []})
    before = [page.get(path) for path in ("/courses", "/districts", "/operators", "/organizations")]

    assert ensure_defaults(db) == SeedReport(districts=0, courses=0, sources=0, organizations=0)
    db.commit()
    assert [page.get(path) for path in ("/courses", "/districts", "/operators", "/organizations")] == before
    assert db.scalars(select(Operator)).all() == []
