"""The promise of services/recalculate.py: a change after an import gives the same as one before it."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sintetik.catalog import OPERATORS
from sintetik.files import (
    OPERATOR_IDS,
    write_attendance,
    write_sheet,
    write_telegram_channel,
    write_telegram_group,
    write_vouchers,
)
from sintetik.world import WorldConfig, build_world
from sqlalchemy import Engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.db.seed import ensure_defaults, read_seed
from app.models import Course, District, Lead, Operator, VoucherCitizen, VoucherGroup
from app.models.enums import ImportStatus
from app.schemas.dictionaries import CourseUpdate, DistrictUpdate, OperatorCreate
from app.services import recalculate
from app.services.dictionary_admin import create_operator, update_course, update_district
from app.services.importers import attendance
from tests.factories import make_user
from tests.importers.conftest import Imports
from tests.settings.centre import (
    ADS,
    ATTENDANCE,
    SHEET,
    VOUCHERS,
    everything,
    fill_dictionaries,
    telegram_files,
)
from tests.settings.conftest import Page

Snapshot = dict[str, list[dict[str, Any]]]
Change = Callable[[Page], None]
TODAY = date(2026, 12, 22)


@pytest.fixture(autouse=True)
def _today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(attendance, "local_today", lambda: TODAY)


class Installation:
    """A panel that can be thrown away and set up again, for telling the same story in another order."""

    def __init__(
        self,
        engine: Engine,
        sessions: sessionmaker[Session],
        client: TestClient,
        imports: Imports,
        fill: Callable[[Session], object],
    ) -> None:
        self.engine, self.sessions, self.client, self.imports = engine, sessions, client, imports
        self.fill = fill

    def start(self) -> Page:
        Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)
        with self.sessions() as db:
            admin = make_user(db)
            self.fill(db)
            db.commit()
        return Page(self.client, admin)

    def load(self, files: list[bytes]) -> None:
        for content in files:
            batch = self.imports.load(content)
            assert batch.status == ImportStatus.DONE, batch.summary

    def results(self) -> Snapshot:
        with self.sessions() as db:
            return everything(db)


def compare(panel: Installation, files: list[bytes], change: Change) -> tuple[Snapshot, Snapshot]:
    """Results before and after a change of imported data. The latter are what a new installation gets."""
    page = panel.start()
    panel.load(files)
    before = panel.results()
    change(page)
    assert page.get("/recalculation")["status"] == "idle"
    recalculated = panel.results()

    page = panel.start()
    change(page)
    panel.load(files)
    imported = panel.results()
    for table in imported:
        assert recalculated[table] == imported[table], table
    return before, recalculated


@pytest.fixture
def panel(
    engine: Engine, session_factory: sessionmaker[Session], client: TestClient, imports: Imports
) -> Installation:
    return Installation(engine, session_factory, client, imports, fill_dictionaries)


FILES = [*telegram_files(), SHEET, VOUCHERS, ATTENDANCE, ADS]


def column(snapshot: Snapshot, table: str, *names: str) -> list[Any]:
    """The values of one column or of several, row by row."""
    return [row[names[0]] if len(names) == 1 else tuple(row[n] for n in names) for row in snapshot[table]]


def found(snapshot: Snapshot) -> dict[tuple[str, int], int]:
    """Whom the voucher list has: ("lead" or "sheet", id) -> citizen."""
    return {
        ("lead", row["lead_id"]) if row["lead_id"] else ("sheet", row["sheet_enrollment_id"]): row[
            "citizen_id"
        ]
        for row in snapshot["matches"]
        if row["is_found"]
    }


# --- One change after another on a very small centre ------------------------------------------------------


def test_courses(panel: Installation) -> None:
    def change(page: Page) -> None:
        page.send("PATCH", "/courses/1", {"aliases": ["uqalash"]})
        page.send("POST", "/courses", {"name": "Tikuvchilik"}, status=201)

    before, after = compare(panel, FILES, change)
    assert column(before, "leads", "course_id", "extra_course_ids") == [
        (None, []),
        (None, []),
        (1, []),
        (1, []),
        (1, []),  # the value explains the strange word in front of it
        (None, []),
        (2, []),
    ]
    assert column(after, "leads", "course_id", "extra_course_ids") == [
        (1, []),
        (1, []),
        (1, []),
        (3, [1]),  # in the order of the card, so the main course is another one now
        (1, []),
        (None, []),
        (2, []),
    ]
    # Card 12 has no labels: a word less in the name, and it is Malika who applied again with card 13.
    assert column(before, "leads", "raw_name", "duplicate_of_id")[1:3] == [
        ("Malika uqalash", None),
        ("Malika", None),
    ]
    assert column(after, "leads", "raw_name", "duplicate_of_id")[1:3] == [("Malika", None), ("Malika", 2)]
    assert found(before) == {("lead", 1): 2, ("lead", 3): 3, ("sheet", 1): 2, ("sheet", 2): 4}
    assert found(after) == found(before) | {("lead", 2): 3}
    assert column(after, "sheet_enrollments", "course_id", "extra_course_ids") == [(1, []), (3, [1]), (2, [])]
    # The first student of G-1 learns something nobody knows; the group takes the course of the next one,
    # and the student known only from attendance takes that of the group.
    assert column(before, "voucher_citizens", "course_id") == [None, None, 1, None, 1, None]
    assert column(after, "voucher_citizens", "course_id") == [None, 1, 1, 3, 1, 1]
    assert column(before, "voucher_groups", "code", "course_id") == [("G-1", None), ("G-2", 1), ("G-3", None)]
    assert column(after, "voucher_groups", "code", "course_id") == [("G-1", 1), ("G-2", 1), ("G-3", 1)]
    assert column(before, "ad_spend", "course_id") == [1, 2, None]
    assert column(after, "ad_spend", "course_id") == [1, 2, 3]


def test_districts(panel: Installation) -> None:
    def change(page: Page) -> None:
        page.send("PATCH", "/districts/2", {"aliases": ["Qo'yliq"]})
        page.send("PATCH", "/districts/3", {"aliases": []})

    before, after = compare(panel, FILES, change)
    assert column(before, "leads", "raw_district", "district_id")[:4] == [
        ("Qo'yliq", None),
        (None, None),
        ("Yunusobod", 1),
        ("Toshkent shahri", 3),
    ]
    assert column(after, "leads", "raw_district", "district_id")[:4] == [
        ("Qo'yliq", 2),
        ("Qo'yliq", 2),
        ("Yunusobod", 1),
        ("Toshkent shahri", None),
    ]
    assert column(before, "voucher_citizens", "district_id") == [None, None, 1, 1, 2, None]
    assert column(after, "voucher_citizens", "district_id") == [2, 2, 1, 1, 2, None]


def test_reports_stay_when_a_course_is_switched_off(panel: Installation) -> None:
    """Not only after the recalculation: every new export of the channel holds the old cards, too."""

    def places() -> dict[str, list[Any]]:
        results = panel.results()
        own = {"leads": "district_id", "voucher_citizens": "district_id"}
        tables = ("leads", "sheet_enrollments", "voucher_citizens", "voucher_groups", "ad_spend")
        return {name: column(results, name, "course_id", own.get(name, "id")) for name in tables} | {
            "kpi_daily": results["kpi_daily"]
        }

    page = panel.start()
    panel.load(FILES)
    before = places()
    page.send("PATCH", "/courses/1", {"is_active": False})
    page.send("PATCH", "/districts/1", {"is_active": False})
    assert places() == before
    panel.load(FILES)
    assert places() == before


def test_operators(panel: Installation) -> None:
    def change(page: Page) -> None:
        body = {"display_name": "Sardor Call", "telegram_id": 7000000002}
        page.send("POST", "/operators", body, status=201)
        page.send("PATCH", "/operators/1", {"aliases": ["TA lidlar muhokamasi"]})

    before, after = compare(panel, FILES, change)
    # The 👍 of card 13 is nameless in the channel: it is taken for that of the nearest comment.
    who = "emoji", "text", "operator_id", "operator_inferred"
    assert column(before, "lead_events", *who) == [
        ("👍", None, None, False),
        ("🆒", None, 1, False),
        ("👎", None, None, False),
        ("🔥", None, None, False),
        ("🤝", None, 1, False),
        (None, "ko'tarmadi", 1, False),
        (None, "ertaga keladi", None, False),
        (None, "keyinroq", None, False),
        (None, "yozib qo'ydim", None, False),
    ]
    assert column(after, "lead_events", *who) == [
        ("👍", None, 2, True),
        ("🆒", None, 1, False),
        ("👎", None, 2, False),
        ("🔥", None, 2, False),
        ("🤝", None, 1, False),
        (None, "ko'tarmadi", 1, False),
        (None, "ertaga keladi", 2, False),
        (None, "keyinroq", 1, False),
        (None, "yozib qo'ydim", 2, False),
    ]
    assert column(before, "leads", "status_operator_id", "responder_id")[2] == (None, None)
    assert column(after, "leads", "status_operator_id", "responder_id")[2] == (2, 2)
    work = [row for row in after["kpi_daily"] if row["dimension"] == "operator"]
    assert [(row["key"], row["leads"], row["keladi"]) for row in work] == [(1, 2, 0), (2, 4, 1)]


def test_operator_who_does_not_count(panel: Installation) -> None:
    def change(page: Page) -> None:
        page.send("PATCH", "/operators/1", {"counts_in_reports": False})

    before, after = compare(panel, FILES, change)
    assert column(before, "leads", "current_status", "events_count")[3] == ("oylayapti", 2)
    assert column(after, "leads", "current_status", "events_count")[3] == (None, 1)


def test_account_taken_away_from_an_operator(panel: Installation) -> None:
    def change(page: Page) -> None:
        page.send("PATCH", "/operators/1", {"telegram_id": None})

    before, after = compare(panel, FILES, change)
    assert column(before, "lead_events", "operator_id").count(1) == 3
    assert column(after, "lead_events", "operator_id").count(1) == 0


def test_institutions(panel: Installation) -> None:
    def change(page: Page) -> None:
        page.send("PATCH", "/organizations/1", {"aliases": ["Yangi asr o'quv markazi"]})

    before, after = compare(panel, FILES, change)
    assert column(before, "voucher_citizens", "is_ours") == [True, True, True, True, False, True]
    assert column(after, "voucher_citizens", "is_ours") == [True] * 6
    assert found(after) == found(before) | {("lead", 4): 5}


def test_status_map(panel: Installation) -> None:
    def change(page: Page) -> None:
        reactions = page.get()["status_map"]["reactions"]
        del reactions["👎"]
        page.send("PUT", "/status_map", {"reactions": reactions | {"🔥": "keladi"}})

    before, after = compare(panel, FILES, change)
    assert column(before, "leads", "current_status")[:4] == ["rad_etdi", None, "keladi", "oylayapti"]
    assert column(after, "leads", "current_status")[:4] == [None, "keladi", "keladi", "oylayapti"]


def test_working_hours(panel: Installation) -> None:
    def change(page: Page) -> None:
        page.send("PUT", "/work", {"start": "10:30", "end": "17:00"})

    before, after = compare(panel, FILES, change)
    times = "first_response_sec", "first_response_work_sec"
    minutes = [40, 55, 60, 75, None, None, 510]  # until the first answer; the last one came at 19:00
    in_work = [40, 55, 60, 75, None, None, 450]
    in_new_work = [10, 30, 40, 60, None, None, 390]

    def seconds(values: list[int | None]) -> list[int | None]:
        return [value and value * 60 for value in values]

    assert column(before, "leads", *times) == list(zip(seconds(minutes), seconds(in_work), strict=True))
    assert column(after, "leads", *times) == list(zip(seconds(minutes), seconds(in_new_work), strict=True))


def test_matching_rules(panel: Installation) -> None:
    def change(page: Page) -> None:
        page.send("PUT", "/matching", {"all_institutions": True})

    before, after = compare(panel, FILES, change)
    assert found(after) == found(before) | {("lead", 4): 5}


def test_words_of_the_cards(panel: Installation) -> None:
    """Also the kind of a card can be taught: posts of the new bot are leads from Instagram from now on."""

    def change(page: Page) -> None:
        cards = page.get()["cards"]
        bot = {"name": "chatbot", "source": "instagram_bot", "phrases": ["chatbotdan"]}
        words = {"name": [*cards["name"], "kimdan"], "course": [*cards["course"], "soha"]}
        page.send("PUT", "/cards", words | {"layouts": [bot, *cards["layouts"]]})

    before, after = compare(panel, FILES, change)
    fields = "parse_state", "raw_name", "course_id", "source_id"
    assert column(before, "leads", *fields)[4:6] == [("ok", "", 1, 5), ("unrecognized", "", None, 5)]
    assert column(after, "leads", *fields)[4:6] == [("ok", "Nodira Rahimova", 1, 5), ("ok", "Olim", 2, 2)]
    assert [row["leads"] for row in before["kpi_daily"] if row["dimension"] == "all"] == [6]
    assert [row["leads"] for row in after["kpi_daily"] if row["dimension"] == "all"] == [7]


# --- Everything at once on the synthetic centre -----------------------------------------------------------


@pytest.fixture(scope="module")
def world_files(tmp_path_factory: pytest.TempPathFactory) -> list[bytes]:
    world = build_world(WorldConfig(end=TODAY, leads=250, citizens=80, groups=4, days=60))
    folder: Path = tmp_path_factory.mktemp("sintetik")
    writers = write_telegram_channel, write_telegram_group, write_sheet, write_vouchers, write_attendance
    return [
        write(world, folder / f"{number}.{'json' if number < 2 else 'xlsx'}").read_bytes()
        for number, write in enumerate(writers)
    ]


def poor_dictionaries(db: Session) -> None:
    """Bare names without any other spelling, half of the operators."""
    ensure_defaults(db)
    for model in (Course, District):
        db.execute(update(model).values(aliases=[]))
    for (name, *_), telegram_id in [*zip(OPERATORS, OPERATOR_IDS, strict=True)][::2]:
        db.add(Operator(display_name=name, telegram_id=telegram_id))


def test_dictionaries_that_grow_after_the_import(panel: Installation, world_files: list[bytes]) -> None:
    """The owner starts with an almost empty dictionary and teaches it everything afterwards."""
    panel.fill = poor_dictionaries
    aliases = {row["code"]: row["aliases"] for name in ("courses", "districts") for row in read_seed(name)}

    def change(_page: Page) -> None:
        with panel.sessions() as db:
            for course in db.scalars(select(Course)).all():
                update_course(db, course.id, CourseUpdate(aliases=aliases[course.code]))
            in_the_world = District.region.in_(["Toshkent shahri", "Toshkent viloyati", "Samarqand viloyati"])
            for district in db.scalars(select(District).where(in_the_world)).all():
                update_district(db, district.id, DistrictUpdate(aliases=aliases[district.code]))
            for (name, *_), telegram_id in [*zip(OPERATORS, OPERATOR_IDS, strict=True)][1::2]:
                create_operator(db, OperatorCreate(display_name=name, telegram_id=telegram_id))
            db.commit()
        recalculate.run(panel.sessions)

    before, after = compare(panel, world_files, change)
    unknown = {
        (table, field): (column(before, table, field).count(None), column(after, table, field).count(None))
        for table, field in (
            ("leads", "course_id"),
            ("leads", "district_id"),
            ("lead_events", "operator_id"),
            ("sheet_enrollments", "course_id"),
            ("voucher_citizens", "course_id"),
        )
    }
    assert unknown == {
        ("leads", "course_id"): (108, 4),
        ("leads", "district_id"): (27, 10),
        ("lead_events", "operator_id"): (215, 0),
        ("sheet_enrollments", "course_id"): (0, 0),
        ("voucher_citizens", "course_id"): (42, 0),
    }


def test_recalculation_without_a_change_changes_nothing(
    panel: Installation, world_files: list[bytes], session_factory: sessionmaker[Session]
) -> None:
    panel.fill = ensure_defaults
    page = panel.start()
    panel.load(world_files)
    before = panel.results()
    with session_factory() as db:
        written = {
            model: db.scalars(select(model.updated_at).order_by(model.id)).all()
            for model in (Lead, VoucherCitizen, VoucherGroup)
        }
    page.send("POST", "/recalculate", status=202)
    assert page.get("/recalculation")["status"] == "idle"
    assert panel.results() == before
    with session_factory() as db:
        for model, times in written.items():
            assert db.scalars(select(model.updated_at).order_by(model.id)).all() == times
