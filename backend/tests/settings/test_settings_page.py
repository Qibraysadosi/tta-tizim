"""Sections of the settings: reading, changing, refusing, and which change starts a recalculation."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog, Setting
from app.services import recalculate
from app.services.app_settings import SECTIONS, AppSettings, load_settings
from app.services.recalculate import Change
from tests.settings.conftest import Page, Trail

IDLE: dict[str, Any] = {
    "status": "idle",
    "changes": [],
    "started_at": None,
    "finished_at": None,
    "error": None,
}


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[set[Change]]:
    """What every recalculation was about; nothing is computed."""
    runs: list[set[Change]] = []
    monkeypatch.setattr(recalculate, "recompute", lambda _db, changes: runs.append(set(changes)))
    return runs


def test_all_sections_with_their_defaults(page: Page) -> None:
    settings = page.get()
    assert settings == AppSettings().model_dump(mode="json")
    assert settings.keys() == SECTIONS.keys()
    assert settings["work"] == {"days": [0, 1, 2, 3, 4, 5], "start": "09:00:00", "end": "18:00:00"}


def test_change_is_stored_and_written_into_the_trail(page: Page, db: Session, trail: Trail) -> None:
    answer = page.send("PUT", "/exam", {"group_hours": 144})
    assert answer["exam"] == {"group_hours": 144, "min_attendance_hours": 60, "recent_days": 30}
    assert answer == page.get()
    assert load_settings(db).exam.group_hours == 144
    row = db.get(Setting, "exam")
    assert row
    assert row.updated_by_id == page.admin.id
    assert trail() == [("settings_updated", "exam", {"changes": {"group_hours": {"from": 120, "to": 144}}})]
    line = db.scalars(select(AuditLog)).one()
    assert (line.user_id, line.object_type, line.ip) == (page.admin.id, "settings", "testclient")


def test_fields_that_are_left_out_stay(page: Page) -> None:
    """A page that was opened before an update of the panel must not reset an option it does not know."""
    page.send("PUT", "/tabel", {"director_name": "Sinov Direktor"})
    answer = page.send("PUT", "/tabel", {"responsible_name": "Sinov Xodim"})
    assert answer["tabel"] == {
        "director_title": "Direktor",
        "director_name": "Sinov Direktor",
        "responsible_title": "Mas'ul xodim",
        "responsible_name": "Sinov Xodim",
    }


def test_signers_lose_what_nobody_can_see(page: Page, db: Session, trail: Trail) -> None:
    """Word puts a vertical tab on the clipboard for a line break; in a document it is not even allowed."""
    typed = {
        "director_title": "Sinov akademiyasi\x0bdirektori ",
        "director_name": "\u200bA.\u00a0A.\t Aliyev\x00\uffff",  # the non-breaking space was meant
        "responsible_title": "O'quv  bo'limi\r\nboshlig'i",
        "responsible_name": " \ufeff",
    }
    clean = {
        "director_title": "Sinov akademiyasi direktori",
        "director_name": "A.\u00a0A. Aliyev",
        "responsible_title": "O'quv bo'limi boshlig'i",
        "responsible_name": "",
    }
    assert page.send("PUT", "/tabel", typed)["tabel"] == clean
    row = db.get_one(Setting, "tabel")
    assert row.value == clean
    page.send("PUT", "/tabel", typed)
    assert len(trail()) == 1  # nothing has changed the second time
    # As it was stored before the panel cleaned these texts; the NUL is one that PostgreSQL never let in.
    row.value = typed | {"director_name": typed["director_name"].replace("\x00", "")}
    db.commit()
    assert page.get()["tabel"] == clean


def test_saving_the_same_values_changes_nothing(page: Page, trail: Trail, started: list[set[Change]]) -> None:
    section = page.get()["matching"]
    assert page.send("PUT", "/matching", section)["matching"] == section
    assert (trail(), started) == ([], [])
    assert page.get("/recalculation") == IDLE


@pytest.mark.parametrize(
    ("section", "values", "change"),
    [
        ("status_map", {"reactions": {"👍": "keladi"}}, Change.STATUS_MAP),
        ("matching", {"q3_enabled": False}, Change.MATCHING),
        ("work", {"days": [0, 1, 2, 3, 4]}, Change.WORK),
        ("cards", {"phone": ["telefon", "bog'lanamiz"]}, Change.CARDS),
        ("leads", {"neglect_hours": 5}, None),
        ("exam", {"min_attendance_hours": 72}, None),
        ("tabel", {"director_title": "Rahbar"}, None),
        ("freshness", {"ads_days": 5}, None),
    ],
)
def test_only_sections_with_stored_results_start_a_recalculation(
    page: Page, started: list[set[Change]], section: str, values: dict[str, Any], change: Change | None
) -> None:
    answer = page.send("PUT", f"/{section}", values)
    assert {name: answer[section][name] for name in values} == values
    assert started == ([{change}] if change else [])
    assert (page.get("/recalculation")["finished_at"] is not None) == bool(change)


def test_every_section_is_known_to_the_tests_above() -> None:
    """A new section must be decided about: does a stored result depend on it?"""
    assert set(SECTIONS) == {
        "status_map",
        "matching",
        "work",
        "cards",
        "leads",
        "exam",
        "tabel",
        "freshness",
    }


def problem(field: str, code: str, **params: Any) -> dict[str, Any]:
    return {"field": field, "code": code, "params": params}


@pytest.mark.parametrize(
    ("section", "values", "problems"),
    [
        (
            "matching",
            {"exact_threshold": 0.5, "added_since": "yaqinda"},
            [
                problem("added_since", "date_from_datetime_parsing"),
                problem("exact_threshold", "greater_than_equal", ge=0.85),
            ],
        ),
        ("exam", {"soat": 120}, [problem("soat", "extra_forbidden")]),
        ("exam", {"group_hours": 10_000}, [problem("group_hours", "less_than_equal", le=9999)]),
        # Too large for `timedelta`: accepted, it would stop every page that tells the age of the data.
        ("freshness", {"ads_days": 10**9}, [problem("ads_days", "less_than_equal", le=3660)]),
        ("work", {"days": [0, 9]}, [problem("days.1", "less_than_equal", le=6)]),
        (
            "cards",
            {"layouts": [{"name": "yangi bot", "source": "telegram"}]},
            [
                problem(
                    "layouts.0.source",
                    "enum",
                    expected="'meta_form', 'instagram_bot', 'site', 'manual' or 'other'",
                )
            ],
        ),
        (
            "status_map",
            {"reactions": {"👍": "kelar"}},
            [
                problem(
                    "reactions.👍",
                    "enum",
                    expected="'kotarmadi', 'keladi', 'rad_etdi', 'raqam_yoq' or 'oylayapti'",
                )
            ],
        ),
        # Our own rules: every validator of app_settings.py has its own code here.
        ("status_map", {"reactions": {" ": "keladi"}}, [problem("reactions", "not_an_emoji")]),
        ("status_map", {"reactions": {"custom": "keladi"}}, [problem("reactions", "not_an_emoji")]),
        ("status_map", {"reactions": {"👍\0": "keladi"}}, [problem("reactions", "not_an_emoji")]),
        # The skin tone is dropped when a reaction is read: every thumb would mean "rad etdi".
        (
            "status_map",
            {"reactions": {"👍": "keladi", "👍🏻": "rad_etdi"}},
            [problem("reactions", "same_emoji_twice")],
        ),
        # PostgreSQL cannot store this character in any text, whatever section it is in.
        ("cards", {"name": ["ism", "f.i\0sh"]}, [problem("name.1", "invisible_character")]),
        ("status_map", {"priority": ["keladi"]}, [problem("priority", "priority_incomplete")]),
        ("matching", {"check_threshold": 0.99}, [problem("check_threshold", "above_exact_threshold")]),
        ("work", {"days": []}, [problem("days", "no_working_days")]),
        ("work", {"start": "18:00"}, [problem("end", "ends_before_start")]),
    ],
)
def test_wrong_values_are_refused_field_by_field(
    page: Page, trail: Trail, section: str, values: dict[str, Any], problems: list[dict[str, Any]]
) -> None:
    before = page.get()
    refusal = page.refused("PUT", f"/{section}", values)
    assert refusal == (422, "settings_invalid", {"section": section, "problems": problems})
    assert (page.get(), trail()) == (before, [])


def test_working_hours_are_always_those_of_tashkent(page: Page) -> None:
    work = page.send("PUT", "/work", {"start": "10:00Z"})["work"]
    assert (work["start"], work["end"]) == ("10:00:00", "18:00:00")


def test_unknown_section(page: Page) -> None:
    assert page.refused("PUT", "/ranglar", {"fon": "qora"}) == (404, "not_found", {})
    assert page.refused("PUT", f"/{recalculate.STATE_KEY}", {}) == (404, "not_found", {})


def test_button_starts_everything_again(page: Page, trail: Trail, started: list[set[Change]]) -> None:
    answer = page.send("POST", "/recalculate", status=202)
    assert (answer["status"], answer["changes"]) == ("waiting", sorted(Change))
    assert started == [set(Change)]
    after = page.get("/recalculation")
    assert (after["status"], after["changes"], after["error"]) == ("idle", [], None)
    assert after["started_at"] <= after["finished_at"]
    assert trail() == [("recalculation_requested", None, {})]
