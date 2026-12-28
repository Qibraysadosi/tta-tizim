"""POST /api/ingest/leads: what is stored, what is refused, what happens when a record is sent again."""

from __future__ import annotations

import logging
import time
from datetime import UTC, date, datetime
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ImportBatch, Lead, LeadEvent, LeadPhone
from app.models.enums import NameLevel, ParseState, SourceCode
from tests.factories import make_course, make_district, make_lead, tashkent
from tests.ingest.conftest import BARE, CARD, LEAD, NOW, Bot, counts, problems


def lead(db: Session, external_id: str = LEAD["external_id"]) -> Lead:
    db.expire_all()
    return db.scalars(select(Lead).where(Lead.external_id == external_id)).one()


def total(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Lead)) or 0


# --- What is stored ---------------------------------------------------------------------------------------


def test_the_body_of_appendix_d(bot: Bot, db: Session) -> None:
    response = bot.leads(LEAD)
    assert (response.status_code, response.json()) == (
        200,
        {"accepted": 1, "repeated": 0, "failed": 0, "errors": []},
    )
    stored = lead(db)
    assert (stored.source.code, stored.raw_text) == (SourceCode.META_FORM, CARD)
    assert (stored.received_at, stored.received_day) == (
        datetime(2026, 12, 22, 4, 15, tzinfo=UTC),
        date(2026, 12, 22),
    )
    assert (stored.raw_name, stored.full_name, stored.name_level) == (
        "Dilnoza Karimova",
        "Karimova Dilnoza",
        NameLevel.FIRST_LAST,
    )
    assert [(p.raw, p.e164, p.is_primary) for p in stored.phones] == [("00 111 22 33", "+998001112233", True)]
    assert (stored.age, stored.raw_district, stored.raw_course) == (24, "Yunusobod", "Buxgalteriya")
    assert stored.district
    assert stored.course
    assert (stored.district.name, stored.course.name) == ("Yunusobod", "Buxgalteriya")
    assert (stored.parse_state, stored.thread_external_id) == (ParseState.OK, None)
    assert stored.import_batch_id is None  # it did not come from a file
    assert db.scalar(select(func.count()).select_from(ImportBatch)) == 0


def test_only_fields_without_a_card(bot: Bot, db: Session) -> None:
    fields = BARE | {"full_name": "Jasur Aliyev", "phones": ["00 222 33 44"], "course": "massaj, vizaj"}
    assert counts(bot.leads(fields)) == (1, 0, 0)
    stored = lead(db, "sayt:1")
    assert (stored.raw_text, stored.parse_state) == ("", ParseState.OK)
    assert stored.parse_format == "api+name+phones+course"  # what the sender has said itself
    assert stored.source.code == SourceCode.OTHER
    assert stored.course
    assert (stored.course.name, len(stored.extra_course_ids)) == ("Massaj", 1)


def test_only_a_card(bot: Bot, db: Session) -> None:
    """Everything is read by the parser of the imports, the source too."""
    assert counts(bot.leads(BARE | {"raw_text": CARD})) == (1, 0, 0)
    stored = lead(db, "sayt:1")
    assert (stored.full_name, stored.age) == ("Karimova Dilnoza", 24)
    assert [phone.e164 for phone in stored.phones] == ["+998001112233"]
    assert stored.course
    assert (stored.course.name, stored.parse_format) == ("Buxgalteriya", "meta_forma")
    assert stored.source.code == SourceCode.META_FORM


def test_given_fields_win_and_the_card_fills_the_gaps(bot: Bot, db: Session) -> None:
    record = BARE | {
        "raw_text": "Malika, 00 111 22 33, massaj, Chilonzor, 30 yosh",
        "full_name": "Malika Rahimova",
        "phones": ["00 555 55 55"],
        "age": None,
        "district": "  ",
        "source": "manual",
    }
    assert counts(bot.leads(record)) == (1, 0, 0)
    stored = lead(db, "sayt:1")
    assert (stored.raw_name, stored.age, stored.source.code) == ("Malika Rahimova", 30, SourceCode.MANUAL)
    assert [phone.e164 for phone in stored.phones] == ["+998005555555"]
    assert (stored.raw_course, stored.raw_district) == ("massaj", "Chilonzor")


def test_given_fields_are_kept_word_for_word(bot: Bot, db: Session) -> None:
    """The dictionaries correct what the parser has guessed, but not what the sender knows."""
    make_district(db, "Toshkent shahri (tuman ko'rsatilmagan)", aliases=["Toshkent shahri"])
    db.commit()
    record = BARE | {
        "raw_text": "Malika, 00 111 22 33, Yunusobod, Chilonzor",
        "full_name": "Malika Yunusobod",
        "district": "Toshkent shahri",
    }
    assert counts(bot.leads(record)) == (1, 0, 0)
    stored = lead(db, "sayt:1")
    assert (stored.raw_name, stored.raw_district) == ("Malika Yunusobod", "Toshkent shahri")

    short = BARE | {"raw_text": "Malika, 00 111 22 33", "full_name": "Malika Yunusobod"}
    assert counts(bot.leads(short)) == (1, 0, 0)
    assert (lead(db, "sayt:1").raw_name, lead(db, "sayt:1").raw_district) == ("Malika Yunusobod", None)


@pytest.mark.parametrize(
    ("fields", "state"),
    [
        ({"full_name": "Malika", "course": "Massaj"}, ParseState.OK),
        ({"phones": ["00 111 22 33"]}, ParseState.PARTIAL),
        ({"course": "Massaj"}, ParseState.PARTIAL),
        ({"raw_text": "Hammaga salom"}, ParseState.UNRECOGNIZED),
        ({"raw_text": "Hammaga salom", "full_name": "Malika", "age": 20}, ParseState.OK),
    ],
)
def test_state_is_judged_like_that_of_an_imported_card(
    bot: Bot, db: Session, fields: dict[str, Any], state: ParseState
) -> None:
    """A card that nobody understands is accepted: it waits in the "tanilmadi" list."""
    assert counts(bot.leads(BARE | fields)) == (1, 0, 0)
    assert lead(db, "sayt:1").parse_state == state


def test_what_people_type_never_rejects_a_lead(bot: Bot, db: Session) -> None:
    """Odd phones, ages, courses and districts are kept or left out, as in the imports."""
    record = BARE | {
        "full_name": "Malika",
        "phones": ["00 111", "998001112266, 00.111.22.77", "+998 00 111-22-77", "yo'q", ""],
        "age": 200,
        "course": "ingliz tili",
        "district": "metro oldi",
    }
    assert counts(bot.leads(record)) == (1, 0, 0)
    stored = lead(db, "sayt:1")
    assert [(p.raw, p.e164, p.is_primary) for p in stored.phones] == [
        ("00 111", None, False),
        ("998001112266", "+998001112266", True),  # the first number that is complete
        ("00.111.22.77", "+998001112277", False),
    ]
    assert (stored.age, stored.course_id, stored.raw_course) == (None, None, "ingliz tili")
    assert (stored.district_id, stored.raw_district) == (None, "metro oldi")

    assert counts(bot.leads(record | {"external_id": "sayt:2", "phones": ["0011122"]})) == (1, 0, 0)
    [broken] = lead(db, "sayt:2").phones
    assert (broken.raw, broken.e164, broken.is_valid) == ("0011122", None, False)


@pytest.mark.parametrize(
    ("sent", "stored"),
    [
        ("2026-12-22T04:15:00Z", datetime(2026, 12, 22, 4, 15, tzinfo=UTC)),
        ("2026-12-22T09:15:00+05:00", datetime(2026, 12, 22, 4, 15, tzinfo=UTC)),
        ("2026-12-21T23:30:00.250-05:00", datetime(2026, 12, 22, 4, 30, 0, 250_000, tzinfo=UTC)),
        (1766376900, datetime(2025, 12, 22, 4, 15, tzinfo=UTC)),  # Unix time, as Telegram gives it to bots
        ("2026-12-22T09:09:00Z", datetime(2026, 12, 22, 9, 9, tzinfo=UTC)),  # a clock nine minutes ahead
    ],
)
def test_times_are_stored_in_utc(bot: Bot, db: Session, sent: Any, stored: datetime) -> None:
    assert counts(bot.leads(LEAD | {"received_at": sent})) == (1, 0, 0)
    assert lead(db).received_at == stored


def test_day_is_that_of_tashkent(bot: Bot, db: Session) -> None:
    bot.leads(LEAD | {"received_at": "2026-12-21T19:30:00Z"})
    assert lead(db).received_day == date(2026, 12, 22)


def test_texts_that_a_database_cannot_store(bot: Bot, db: Session) -> None:
    """PostgreSQL refuses NUL; halves of characters cannot be written anywhere."""
    assert counts(bot.leads(LEAD | {"full_name": "Dil\x00noza", "raw_text": "Ism:\x00 Dilnoza"})) == (1, 0, 0)
    assert (lead(db).raw_name, lead(db).raw_text) == ("Dilnoza", "Ism: Dilnoza")
    half = "\ud83d"
    records: list[dict[str, Any]] = [
        BARE | {name: f"x{half}"} for name in ("raw_text", "full_name", "district", "course")
    ]
    records += [BARE | {"phones": [half]}, BARE | {"external_id": half}, BARE | {half: 1}]
    response = bot.leads(*records)
    assert [(code, field) for _, code, field in problems(response)] == [
        ("invalid", "raw_text"),
        ("invalid", "full_name"),
        ("invalid", "district"),
        ("invalid", "course"),
        ("invalid", "phones.0"),
        ("invalid", "external_id"),
        ("invalid", None),
    ]


def test_long_line_without_labels_does_not_block_everybody(bot: Bot, db: Session) -> None:
    """All other requests have to wait for it. The course is found like in an import."""
    text = (
        "Ism: Malika\nTelefon: 00 111 22 33\nsalom men massaj kursiga yozilmoqchi edim " + "yana gap " * 200
    )
    start = time.process_time()
    assert counts(bot.leads(BARE | {"raw_text": text})) == (1, 0, 0)
    assert time.process_time() - start < 5
    stored = lead(db, "sayt:1")
    assert (stored.raw_name, stored.raw_text) == ("Malika", text.strip())
    assert stored.course
    assert stored.course.name == "Massaj"


# --- Sent again -------------------------------------------------------------------------------------------


def test_repeated_lead_changes_nothing(bot: Bot, db: Session) -> None:
    bot.leads(LEAD)
    before = lead(db).updated_at
    assert counts(bot.leads(LEAD)) == (0, 1, 0)
    assert counts(bot.leads(LEAD | {"received_at": "2026-12-22T09:15:00+05:00"})) == (0, 1, 0)
    assert (total(db), lead(db).updated_at) == (1, before)


def test_changed_lead_is_updated(bot: Bot, db: Session) -> None:
    bot.leads(LEAD)
    changed = LEAD | {"phones": ["00 999 99 99"], "course": "Massaj"}
    assert counts(bot.leads(changed)) == (1, 0, 0)
    stored = lead(db)
    assert stored.course
    assert (stored.course.name, [phone.e164 for phone in stored.phones]) == ("Massaj", ["+998009999999"])
    assert (total(db), db.scalar(select(func.count()).select_from(LeadPhone))) == (1, 1)


def test_same_lead_twice_in_one_request(bot: Bot, db: Session) -> None:
    """The last one counts."""
    assert counts(bot.leads(LEAD, LEAD | {"age": 25}, LEAD | {"age": 26})) == (1, 2, 0)
    assert (total(db), lead(db).age) == (1, 26)


def test_short_record_does_not_wipe_out_the_card(bot: Bot, db: Session) -> None:
    """The text came with an import or an earlier request: it stays, and still fills the gaps."""
    bot.leads(LEAD)
    short = BARE | {"external_id": LEAD["external_id"], "full_name": "Dilnoza Karimova"}
    assert counts(bot.leads(short)) == (0, 1, 0)
    assert counts(bot.leads(short | {"course": "Massaj"})) == (1, 0, 0)
    stored = lead(db)
    assert (stored.raw_text, stored.age, stored.raw_course) == (CARD, 24, "Massaj")
    assert stored.source.code == SourceCode.META_FORM


def test_field_that_is_left_out_becomes_empty(bot: Bot, db: Session) -> None:
    """A record describes the whole lead. Without a card there is nothing to fill the gap from."""
    fields = BARE | {"full_name": "Malika Rahimova", "phones": ["00 111 22 33"], "course": "Massaj"}
    bot.leads(fields)
    assert counts(bot.leads(BARE | {"full_name": "Malika Rahimova"})) == (1, 0, 0)
    stored = lead(db, "sayt:1")
    assert (stored.raw_course, stored.course_id, stored.phones) == (None, None, [])


def test_chat_id_as_bots_see_it(bot: Bot, db: Session) -> None:
    """-1001234567890 in a bot is 1234567890 in an export."""
    assert counts(bot.leads(LEAD | {"external_id": "tg:-1001234567890:7"})) == (1, 0, 0)
    assert counts(bot.leads(LEAD | {"external_id": "tg:1234567890:7"})) == (0, 1, 0)
    assert lead(db, "tg:1234567890:7")


def test_lead_that_is_known_by_its_copy_in_the_group(bot: Bot, db: Session) -> None:
    known = make_lead(db, received_at=tashkent("2026-12-22", "09:15"), external_id="tg:1:5", raw_text=CARD)
    known.thread_external_id = "tg:2:9"
    db.commit()
    assert counts(bot.leads(LEAD | {"external_id": "tg:2:9"})) == (1, 0, 0)
    assert (total(db), lead(db, "tg:1:5").thread_external_id) == (1, "tg:2:9")


# --- Refused ----------------------------------------------------------------------------------------------


def test_wrong_records_do_not_stop_the_others(bot: Bot, db: Session) -> None:
    response = bot.leads(
        LEAD,
        LEAD | {"external_id": "tg:kanal:2", "received_at": "2026-12-22T04:15:00"},
        "matn",
        LEAD | {"external_id": "tg:kanal:3"},
        LEAD | {"external_id": "bo'sh joy"},
    )
    assert response.json() == {
        "accepted": 2,
        "repeated": 0,
        "failed": 3,
        "errors": [
            {
                "index": 1,
                "external_id": "tg:kanal:2",
                "code": "time_without_zone",
                "field": "received_at",
            },
            {"index": 2, "external_id": None, "code": "invalid", "field": None},
            {"index": 4, "external_id": None, "code": "invalid", "field": "external_id"},
        ],
    }
    assert sorted(db.scalars(select(Lead.external_id))) == ["tg:kanal:12345", "tg:kanal:3"]


ABSENT = object()


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("external_id", ABSENT, "required"),
        ("external_id", None, "invalid"),
        ("external_id", 12345, "invalid"),
        ("external_id", "", "required"),
        ("external_id", "tg:1:5\n", "invalid"),
        ("external_id", "tg:1:\x00", "invalid"),
        ("external_id", "x" * 121, "too_long"),
        ("received_at", ABSENT, "required"),
        ("received_at", None, "invalid"),
        ("received_at", "kecha", "invalid"),
        ("received_at", "2026-12-22T04:15:00", "time_without_zone"),
        ("received_at", "2026-12-22", "time_without_zone"),
        ("received_at", "2026-12-22T09:11:00Z", "time_in_future"),
        ("received_at", "2027-12-22T04:15:00Z", "time_in_future"),
        ("received_at", "9999-12-31T23:59:59-05:00", "time_in_future"),
        ("received_at", "1999-12-31T23:59:59Z", "time_too_early"),
        ("received_at", "0001-01-01T00:00:00+05:00", "time_too_early"),
        ("received_at", 0, "time_too_early"),
        ("source", "tiktok", "unknown_value"),
        ("raw_text", "x" * 4097, "too_long"),
        ("raw_text", {"text": "x"}, "invalid"),
        ("full_name", "x" * 256, "too_long"),
        ("phones", "00 111 22 33", "invalid"),
        ("phones", [998001112233], "invalid"),
        ("phones", ["00 111 22 33"] * 11, "too_long"),
        ("phones", ["1" * 121], "too_long"),
        ("age", "yigirma", "invalid"),
        ("age", 24.5, "invalid"),
        ("district", "x" * 256, "too_long"),
        ("course", "x" * 256, "too_long"),
        ("phone", "00 111 22 33", "unknown_field"),
    ],
)
def test_wrong_fields(bot: Bot, db: Session, field: str, value: Any, code: str) -> None:
    record = {name: old for name, old in (LEAD | {field: value}).items() if old is not ABSENT}
    [(index, actual, place)] = problems(bot.leads(record))
    assert (index, actual, (place or "").split(".")[0]) == (0, code, field)
    assert total(db) == 0


@pytest.mark.parametrize("fields", [{}, {"raw_text": " \n"}, {"full_name": "", "phones": []}, {"age": 3}])
def test_lead_that_says_nothing(bot: Bot, db: Session, fields: dict[str, Any]) -> None:
    response = bot.leads(BARE | fields)
    assert response.json()["errors"] == [
        {"index": 0, "external_id": "sayt:1", "code": "empty_lead", "field": None}
    ]
    assert total(db) == 0


def test_first_problem_of_a_record_is_reported(bot: Bot) -> None:
    """One error per failed record: the bot can go through the list and knows what was not taken."""
    response = bot.leads({"received_at": "2026-12-22", "age": "x"}, {"external_id": "sayt:1", "z": 1})
    assert problems(response) == [(0, "required", "external_id"), (1, "required", "received_at")]
    assert response.json()["failed"] == 2


def test_empty_list(bot: Bot) -> None:
    assert counts(bot.leads()) == (0, 0, 0)


# --- Personal data ----------------------------------------------------------------------------------------


def test_errors_and_logs_quote_no_personal_data(bot: Bot, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    response = bot.leads(LEAD, LEAD | {"age": "Dilnoza"}, LEAD | {"received_at": "00 111 22 33"})
    assert counts(response) == (1, 0, 2)
    for text in (response.text, caplog.text):
        assert "ilnoza" not in text
        assert "111" not in text


def test_nothing_else_is_touched(bot: Bot, db: Session) -> None:
    other = make_lead(db, received_at=tashkent("2026-12-20"), course_id=make_course(db, "Tikuvchilik").id)
    db.commit()
    before = other.updated_at
    bot.leads(LEAD)
    assert lead(db, other.external_id).updated_at == before
    assert db.scalar(select(func.count()).select_from(LeadEvent)) == 0
    assert max(db.scalars(select(Lead.received_at))) < NOW
