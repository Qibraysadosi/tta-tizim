"""Values that the settings page refuses because the whole panel would suffer from them."""

from __future__ import annotations

from typing import Any

import pytest

from app.services.leads_card import CardFormats
from tests.settings.conftest import Page

WORDS = [name for name in CardFormats.model_fields if name != "layouts"]


def problems_of(page: Page, section: str, values: dict[str, Any]) -> list[dict[str, Any]]:
    status, code, params = page.refused("PUT", section, values)
    assert (status, code) == (422, "settings_invalid")
    problems: list[dict[str, Any]] = params["problems"]
    return problems


@pytest.mark.parametrize("words", [[], [""], [" ", "—"]], ids=["none", "empty", "without a letter"])
@pytest.mark.parametrize("field", WORDS)
def test_list_of_card_words_keeps_a_word(page: Page, field: str, words: list[str]) -> None:
    """All cards are read again after a change: without the words of the name most leads would lose theirs."""
    problems = problems_of(page, "/cards", {field: words})
    assert problems == [{"field": field, "code": "no_words", "params": {}}]
    assert page.get()["cards"][field] == list(getattr(CardFormats(), field))


def test_one_word_is_enough(page: Page) -> None:
    assert page.send("PUT", "/cards", {"name": ["", "ism"]})["cards"]["name"] == ["", "ism"]


@pytest.mark.parametrize("field", ["added_since", "voucher_since"])
@pytest.mark.parametrize(
    ("day", "code", "limit"),
    [
        ("0001-01-01", "greater_than_equal", {"ge": "2020-01-01"}),
        ("9999-12-31", "less_than_equal", {"le": "2099-12-31"}),
    ],
)
def test_year_that_nobody_can_have_meant(
    page: Page, field: str, day: str, code: str, limit: dict[str, Any]
) -> None:
    problems = problems_of(page, "/matching", {field: day})
    assert problems == [{"field": field, "code": code, "params": limit}]


def test_digit_in_a_key_cap_is_an_emoji(page: Page) -> None:
    reactions = {"1\ufe0f\u20e3": "keladi", "#\u20e3": "rad_etdi"}
    assert page.send("PUT", "/status_map", {"reactions": reactions})["status_map"]["reactions"] == reactions
    for text in ("1", "12\u20e3", "1\ufe0f"):
        [problem] = problems_of(page, "/status_map", {"reactions": {text: "keladi"}})
        assert problem["code"] == "not_an_emoji"
