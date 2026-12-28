"""The funnel with its comparisons, and the quality of the cards."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.orm import Session

from tests.api.conftest import Panel
from tests.api.world import World, refresh
from tests.factories import make_event, make_lead

STAGES = ["lead", "processed", "keladi", "voucher", "studying", "finished"]


def _counts(stages: list[dict[str, Any]]) -> list[int | None]:
    assert [stage["stage"] for stage in stages] == STAGES
    return [stage["count"] for stage in stages]


def test_stages(rahbar: Panel, world: World) -> None:
    funnel = rahbar.get("/funnel")
    assert funnel["period"] == {"first_day": "2026-11-23", "last_day": "2026-12-22"}
    assert funnel["groups"] == []
    assert _counts(funnel["stages"]) == [7, 4, 4, 4, 3, 1]
    # nodira is in the voucher system, though nobody has marked her "keladi"
    assert [stage["direct"] for stage in funnel["stages"]] == [7, 4, 3, 4, 3, 1]
    assert [stage["step_share"] for stage in funnel["stages"]] == [None, 4 / 7, 1.0, 1.0, 0.75, 1 / 3]
    assert [stage["total_share"] for stage in funnel["stages"]] == [1.0, 4 / 7, 4 / 7, 4 / 7, 3 / 7, 1 / 7]
    assert [stage["to_check"] for stage in funnel["stages"]] == [None, None, None, 1, None, None]


@pytest.mark.parametrize(
    ("by", "expected"),
    [
        (
            "course",
            [
                ("massaj", "Massaj", None, [3, 2, 2, 2, 1, 0], 1),  # dilnoza, malika, nodira
                ("smm", "SMM", None, [3, 2, 2, 2, 2, 1], 0),  # vali, again, bek
                (None, None, None, [1, 0, 0, 0, 0, 0], 0),  # jasur
            ],
        ),
        (
            "district",
            [
                (
                    "yunusobod",
                    "Yunusobod",
                    "Toshkent shahri",
                    [3, 3, 3, 3, 2, 0],
                    1,
                ),  # dilnoza, again, nodira
                ("chilonzor", "Chilonzor", "Toshkent shahri", [2, 1, 1, 1, 1, 1], 0),  # vali, jasur
                (None, None, None, [2, 0, 0, 0, 0, 0], 0),  # malika, bek
            ],
        ),
        (
            "source",
            [
                ("meta", "meta_form", None, [5, 2, 2, 2, 2, 0], 0),
                ("site", "site", None, [2, 2, 2, 2, 1, 1], 1),
            ],
        ),
    ],
)
def test_comparison(
    rahbar: Panel,
    world: World,
    by: str,
    expected: list[tuple[str | None, str | None, str | None, list[int], int]],
) -> None:
    groups = rahbar.get("/funnel", group_by=by)["groups"]
    assert [
        (
            group["id"],
            group["name"],
            group["region"],
            _counts(group["stages"]),
            group["stages"][3]["to_check"],
        )
        for group in groups
    ] == [(key and getattr(world, key), *rest) for key, *rest in expected]


def test_groups_are_only_courses_districts_and_sources(rahbar: Panel) -> None:
    assert rahbar.status("/funnel", group_by="day") == rahbar.status("/funnel", group_by="operator") == 422


def test_without_a_voucher_list_the_last_stages_are_unknown(db: Session, rahbar: Panel) -> None:
    lead = make_lead(db)
    db.commit()

    def funnels() -> list[Any]:
        by_course = rahbar.get("/funnel", group_by="course")["groups"]
        return [rahbar.get("/funnel")["stages"], by_course[0]["stages"]]

    # Nor is there any reaction or comment: what the operators did is not known either.
    assert [_counts(stages) for stages in funnels()] == [[1, None, None, None, None, None]] * 2
    make_event(db, lead)
    refresh(db)
    for stages in funnels():
        assert _counts(stages) == [1, 1, 0, None, None, None]
        assert stages[3]["to_check"] is None


def test_empty_period_has_no_funnel(rahbar: Panel, world: World) -> None:
    january = {"from_": "2026-01-01", "to": "2026-01-31"}
    funnel = rahbar.get("/funnel", group_by="course", **january)
    assert (funnel["stages"], funnel["groups"]) == ([], [])


# ----------------------------------------------------------------------------------------------- quality
def test_defects_of_the_cards(rahbar: Panel, world: World) -> None:
    quality = rahbar.get("/quality")
    assert quality["period"] == {"first_day": "2026-11-23", "last_day": "2026-12-22"}
    assert quality["defects"] == {
        "cards": 8,
        "no_valid_phone": {"count": 2, "share": 0.25},  # jasur, unread
        "unknown_course": {"count": 1, "share": 0.125},  # jasur
        "no_course": {"count": 1, "share": 0.125},  # unread
        "unknown_district": {"count": 1, "share": 0.125},  # bek
        "no_district": {"count": 2, "share": 0.25},  # malika, unread
        "without_course": {"count": 1, "share": 0.125},  # jasur
        "without_district": {"count": 2, "share": 0.25},  # bek, malika
        "unrecognized": {"count": 1, "share": 0.125},
        "duplicates": {"count": 1, "share": 0.125},  # again
    }
    assert rahbar.get("/quality", source_id=world.site)["defects"]["cards"] == 2
    # The home page links these four to the list of leads, which has to be as long as the number says.
    lists: dict[str, dict[str, Any]] = {
        "without_course": {"course_id": 0},
        "without_district": {"district_id": 0},
        "unrecognized": {"unrecognized": True},
        "duplicates": {"duplicates": True},
    }
    for name, chosen in lists.items():
        assert rahbar.get("/leads", **chosen)["total"] == quality["defects"][name]["count"], name


def test_quality_of_an_empty_period(rahbar: Panel, world: World) -> None:
    assert rahbar.get("/quality", from_="2026-01-01", to="2026-01-31")["defects"] is None
