"""The documents and the pages use the same words: one number must not have two names.

The words of the pages are read from the dictionary of the frontend, so a new name there fails here.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.models.enums import LeadStatus, MatchFlag, MatchRule
from app.services.exports import texts as t
from app.services.metrics.funnel import Stage

DICTIONARY = Path(__file__).parents[3] / "frontend/src/i18n/uz"


@pytest.fixture(scope="module")
def panel() -> dict[str, str]:
    """Texts of the pages by their keys."""
    entry = re.compile(r'^\s*"([\w.]+)":\s*"([^"\\]*)",$', re.MULTILINE)
    return {
        key: text for file in DICTIONARY.glob("*.ts") for key, text in entry.findall(file.read_text("utf-8"))
    }


def test_stages(panel: dict[str, str]) -> None:
    assert {stage: panel[f"funnel.stage.{stage}"] for stage in Stage} == t.STAGES
    assert t.STAGES[Stage.STUDYING] == "O'qiyapti yoki tugatgan"  # it counts both


def test_statuses(panel: dict[str, str]) -> None:
    statuses: list[LeadStatus | None] = [*LeadStatus, None]
    assert {status: panel[f"status.{status or 'none'}"] for status in statuses} == t.STATUS_NAMES
    assert panel["status.strip"] == t.STATUSES


def test_what_was_not_recognised(panel: dict[str, str]) -> None:
    unknown = [panel[f"filter.unknown.{kind}"] for kind in ("course", "district", "operator")]
    assert unknown == [t.UNKNOWN_COURSE, t.UNKNOWN_DISTRICT, t.UNKNOWN_OPERATOR]


def test_columns_of_the_list_of_leads(panel: dict[str, str]) -> None:
    columns = {
        **{"received": t.RECEIVED, "phone": t.PHONE, "course": t.COURSE, "district": t.DISTRICT},
        **{"age": t.AGE, "source": t.SOURCE, "status": t.STATUS, "operator": t.OPERATOR},
    }
    assert {name: panel[f"leads.{name}"] for name in columns} == columns
    assert panel["reports.kind.leads_xlsx"] == t.LEADS


def test_answers_of_the_matching(panel: dict[str, str]) -> None:
    """In a table with many rows they begin with a small letter."""
    assert {rule: panel[f"match.by.{rule}"] for rule in MatchRule} == t.COMPARED
    assert (panel["match.found"].lower(), panel["match.not_found"].lower()) == (t.FOUND, t.NOT_FOUND)
    marks = {MatchFlag.CHECK: "check", MatchFlag.MULTIPLE: "several", MatchFlag.NO_NAME: "no_name"}
    assert {flag: panel[f"match.{mark}"].lower() for flag, mark in marks.items()} == t.MARKS
