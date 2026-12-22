"""Column types that protect the database from what uploaded files contain."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy.exc import StatementError
from sqlalchemy.orm import Session

from app.models import AdSpend, Lead
from app.models.enums import LeadStatus
from tests.factories import make_lead, tashkent


def test_file_text_is_cut_and_freed_of_nul(db: Session) -> None:
    lead = make_lead(db, raw_text="Ism:\x00 Dilnoza", raw_course="k" * 300)
    db.expire_all()
    assert lead.raw_text == "Ism: Dilnoza"
    assert lead.raw_course == "k" * 255


def test_long_advert_names_are_kept_whole(db: Session) -> None:
    row = AdSpend(
        row_key="r", day=tashkent("2026-12-22").date(), campaign="c" * 400, ad_set="s" * 400, spend=1
    )
    db.add(row)
    db.flush()
    db.expire_all()
    assert (len(row.campaign), len(row.ad_set or "")) == (400, 400)


def test_codes_come_back_as_enum_members_and_typos_are_refused(db: Session) -> None:
    lead = make_lead(db, current_status="keladi")
    db.expire_all()
    assert lead.current_status is LeadStatus.KELADI
    with pytest.raises(StatementError):
        make_lead(db, current_status="kelladi")


def test_naive_datetimes_are_refused(db: Session) -> None:
    lead: Lead = make_lead(db)
    lead.first_response_at = datetime(2026, 12, 22, 10)  # noqa: DTZ001
    with pytest.raises(StatementError, match="naive"):
        db.flush()
