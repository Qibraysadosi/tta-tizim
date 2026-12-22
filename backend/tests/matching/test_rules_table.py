"""Appendix C of the TZ through the pure engine. S19 (sheet rows) is in test_matching_service.py."""

from __future__ import annotations

import pytest

from app.services.app_settings import MatchingSettings
from app.services.matching import Matcher
from tests.matching.cases import CASES, Case
from tests.matching.helpers import D1, D2


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.number)
def test_appendix_c(case: Case) -> None:
    matcher = Matcher(case.citizens, case.settings)
    for subject in case.subjects:
        result = matcher.match(subject)
        assert result.is_found is (case.rule is not None)
        assert (result.rule, result.citizen_id, result.flags) == (case.rule, case.citizen_id, case.flags)


def test_no_row_of_the_appendix_is_forgotten() -> None:
    numbers = {case.number.split("-")[0] for case in CASES}
    assert numbers == {f"S{i}" for i in range(1, 23)} - {"S19"}


def test_default_dates_are_those_of_the_appendix() -> None:
    settings = MatchingSettings()
    assert (settings.added_since, settings.voucher_since) == (D1, D2)
