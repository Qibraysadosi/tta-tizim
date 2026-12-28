"""The list of leads and a single lead."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Lead, Operator, VoucherCitizen
from app.models.enums import LeadStatus, Role
from tests.api.conftest import OpenPanel, Panel
from tests.api.world import AS_OF, CARD, World, refresh
from tests.factories import make_event, make_lead, phone, tashkent


def _ids(panel: Panel, **params: Any) -> list[int]:
    return [row["id"] for row in panel.get("/leads", **params)["items"]]


# ---------------------------------------------------------------------------------------------- the list
def test_newest_first_with_everything_a_line_shows(rahbar: Panel, world: World) -> None:
    w, page = world, rahbar.get("/leads")
    newest_first = [w.bek, w.nodira, w.jasur, w.malika_lead, w.again, w.vali, w.dilnoza]
    assert [row["id"] for row in page["items"]] == newest_first
    assert (page["total"], page["page"], page["page_size"], page["as_of"]) == (7, 1, 50, AS_OF)
    assert page["items"][4] == {
        "id": w.again,
        "received_at": "2026-12-21T04:30:00Z",
        "full_name": "Karimova Dilnoza",
        "excerpt": None,
        "phone": phone(1),
        "age": None,
        "is_eligible": None,
        "course": {"id": w.smm, "name": "SMM"},
        "raw_course": None,
        "district": {"id": w.yunusobod, "name": "Yunusobod", "region": "Toshkent shahri"},
        "raw_district": None,
        "source": {"id": w.meta, "name": "meta_form"},
        "status": "keladi",
        "operator": {"id": w.aziza, "name": "Aziza"},
        "comments": 0,
        "is_processed": True,
        "is_neglected": False,
        "waiting_sec": None,
        "is_duplicate": True,
        "in_voucher": True,
        "to_check": False,
    }


def test_waiting_leads(rahbar: Panel, world: World) -> None:
    """Three working hours before 14:00 is 11:00: what came until then and was not touched is neglected."""
    waiting = {
        row["id"]: (row["is_neglected"], row["waiting_sec"], row["is_processed"], row["operator"])
        for row in rahbar.get("/leads", status="none")["items"]
    }
    assert waiting == {
        world.malika_lead: (True, 19_800, False, None),  # Monday 17:30-18:00 and Tuesday 09:00-14:00
        world.jasur: (True, 18_000, False, None),
        world.bek: (False, 3_600, False, None),
    }


def test_what_was_not_recognised_is_shown_as_written(rahbar: Panel, world: World) -> None:
    rows = {row["id"]: row for row in rahbar.get("/leads")["items"]}
    jasur, bek = rows[world.jasur], rows[world.bek]
    assert (jasur["course"], jasur["raw_course"], jasur["phone"]) == (None, "ingliz tili", "00 111 22 3")
    assert (bek["district"], bek["raw_district"]) == (None, "metro oldi")


def test_age_is_compared_with_the_settings(rahbar: Panel, world: World) -> None:
    ages = {row["id"]: (row["age"], row["is_eligible"]) for row in rahbar.get("/leads")["items"]}
    assert (ages[world.dilnoza], ages[world.vali], ages[world.bek]) == ((24, True), (16, False), (None, None))


def test_pages(rahbar: Panel, world: World) -> None:
    everything = _ids(rahbar)
    assert _ids(rahbar, page_size=3) + _ids(rahbar, page_size=3, page=2) == everything[:6]
    last = rahbar.get("/leads", page_size=3, page=3)
    assert ([row["id"] for row in last["items"]], last["total"], last["page"]) == (everything[6:], 7, 3)
    assert rahbar.get("/leads", page=9)["items"] == []
    assert rahbar.status("/leads", page=0) == rahbar.status("/leads", page_size=201) == 422


def test_leads_of_one_moment_keep_their_order(db: Session, rahbar: Panel) -> None:
    same = [make_lead(db, received_at=tashkent("2026-12-22", "10:00")).id for _ in range(5)]
    db.commit()
    pages = [_ids(rahbar, page_size=2, page=page) for page in (1, 2, 3)]
    assert pages == [[same[4], same[3]], [same[2], same[1]], [same[0]]]


def test_filters_of_the_page(rahbar: Panel, world: World) -> None:
    w = world
    assert _ids(rahbar, status="keladi") == [w.again, w.vali, w.dilnoza]
    assert _ids(rahbar, status=["rad_etdi", "none"]) == [w.bek, w.nodira, w.jasur, w.malika_lead]
    assert _ids(rahbar, status="kotarmadi") == []  # an earlier status of `again`, not the current one
    assert _ids(rahbar, neglected=True) == [w.jasur, w.malika_lead]
    assert _ids(rahbar, neglected=False) == [w.bek, w.nodira, w.again, w.vali, w.dilnoza]
    assert _ids(rahbar, duplicates=True) == [w.again]
    assert len(_ids(rahbar, duplicates=False)) == 6
    assert _ids(rahbar, in_voucher=True) == [w.nodira, w.again, w.vali, w.dilnoza]
    assert _ids(rahbar, in_voucher=False) == [w.bek, w.jasur, w.malika_lead]
    assert _ids(rahbar, in_voucher=True, status="rad_etdi", course_id=w.massaj) == [w.nodira]
    assert rahbar.status("/leads", status="kelmaydi") == 422


def test_leads_behind_the_numbers_of_the_operators(rahbar: Panel, world: World) -> None:
    """There a day is the day of the work: `again` arrived on Monday, Aziza called her on Tuesday."""
    tuesday = {"from_": "2026-12-22", "to": "2026-12-22", "operator_id": world.aziza}
    assert _ids(rahbar, **tuesday) == [world.nodira]
    assert _ids(rahbar, by="work", **tuesday) == [world.nodira, world.again]
    for operator_id in (world.aziza, world.malika, 0, world.owner):
        handled = rahbar.get("/operators", operator_id=operator_id)["total"]["handled"]
        assert rahbar.get("/leads", operator_id=operator_id, by="work")["total"] == handled
    assert _ids(rahbar, by="work", unrecognized=True) == []


def test_same_neglected_leads_as_on_the_home_page(db: Session, rahbar: Panel, world: World) -> None:
    """Both must agree to the second: 11:00 is exactly three working hours before 14:00."""
    limit = make_lead(db, received_at=tashkent("2026-12-22", "11:00"), course_id=world.massaj)
    make_lead(db, received_at=tashkent("2026-12-22", "11:00") + timedelta(seconds=1), course_id=world.massaj)
    db.commit()
    assert _ids(rahbar, neglected=True) == [limit.id, world.jasur, world.malika_lead]
    marked = [row["id"] for row in rahbar.get("/leads")["items"] if row["is_neglected"]]
    assert marked == [limit.id, world.jasur, world.malika_lead]
    for params in ({}, {"course_id": world.massaj}, {"from_": "2026-12-22"}):
        tile = rahbar.get("/overview", **params)["tiles"]["neglected"]["count"]
        assert rahbar.get("/leads", neglected=True, **params)["total"] == tile


def test_unrecognised_cards_are_a_list_of_their_own(rahbar: Panel, world: World) -> None:
    (card,) = rahbar.get("/leads", unrecognized=True)["items"]
    assert (card["id"], card["full_name"]) == (world.unread, None)
    assert card["excerpt"] == "YANGI ARIZA +998 00 000-00-08 ga yozing"
    # nothing that is said about leads applies to it
    assert (card["is_neglected"], card["waiting_sec"], card["in_voucher"]) == (False, None, None)


def test_long_card_is_cut_in_the_list(db: Session, rahbar: Panel, world: World) -> None:
    db.get_one(Lead, world.unread).raw_text = "so'z " * 100
    db.commit()
    (card,) = rahbar.get("/leads", unrecognized=True)["items"]
    assert len(card["excerpt"]) == 120


def test_without_a_voucher_list_nobody_can_tell(db: Session, rahbar: Panel) -> None:
    make_lead(db)
    db.commit()
    (row,) = rahbar.get("/leads")["items"]
    assert (row["in_voucher"], row["to_check"]) == (None, False)
    assert _ids(rahbar, in_voucher=True) == _ids(rahbar, in_voucher=False) == []


def test_empty_database(rahbar: Panel) -> None:
    for params in ({}, {"neglected": True}, {"neglected": False}, {"q": "malika"}):
        page = rahbar.get("/leads", **params)
        assert (page["items"], page["total"], page["as_of"]) == ([], 0, None)


# ------------------------------------------------------------------------------------------------ search
@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Dilnoza", ["again", "dilnoza"]),
        ("дилноз", ["again", "dilnoza"]),
        ("  karimova   DILNOZA ", ["again", "dilnoza"]),
        ("dilnoza karim", ["again", "dilnoza"]),  # any order, parts of words
        ("Raximova", ["nodira"]),  # x for h
        ("Olimof", []),
        ("Алиев", ["vali"]),
        ("000 00 06", ["nodira"]),
        ("+998 00 000-00-0", ["bek", "nodira", "malika_lead", "again", "vali", "dilnoza"]),
        ("998000000009", ["again"]),  # the second number of the lead
        ("karimova 0000009", ["again"]),  # both have to fit
        ("aliyev 0000009", []),
        ("%", []),
        ("_", []),
        ("ь", []),  # has no Latin form
        ("🌸", []),
        ("王", []),
    ],
)
def test_search(rahbar: Panel, world: World, text: str, found: list[str]) -> None:
    assert _ids(rahbar, q=text) == [getattr(world, name) for name in found]


def test_search_finds_what_the_screen_shows(db: Session, rahbar: Panel) -> None:
    lead = make_lead(db, "Каримова Дилноза Ғайрат қизи")
    db.commit()
    shown = rahbar.get("/leads")["items"][0]["full_name"]
    assert shown == "Karimova Dilnoza G'ayrat qizi"
    assert _ids(rahbar, q=shown) == [lead.id]
    assert _ids(rahbar, q="Ғайрат") == _ids(rahbar, q="g‘ayrat QIZI") == [lead.id]


def test_search_text_is_limited(rahbar: Panel) -> None:
    assert rahbar.status("/leads", q="a" * 101) == 422
    assert rahbar.status("/leads", q="a\x00b") == 422


# --------------------------------------------------------------------------------------------- one lead
def test_a_lead_with_its_history(rahbar: Panel, world: World) -> None:
    detail = rahbar.get(f"/leads/{world.dilnoza}")
    assert detail["lead"]["id"] == world.dilnoza
    assert detail["raw_text"] == CARD
    assert detail["parse_state"] == "ok"
    assert detail["phones"] == [{"number": phone(1), "is_primary": True, "is_valid": True}]
    assert detail["status_at"] == "2026-12-14T05:30:00Z"
    assert detail["responder"] == {"id": world.aziza, "name": "Aziza"}
    assert detail["first_response_at"] == "2026-12-14T05:10:00Z"
    assert (detail["first_response_sec"], detail["first_response_work_sec"]) == (600, 600)
    comment, reaction = detail["events"]
    assert comment == {
        "id": comment["id"],
        "kind": "comment",
        "at": "2026-12-14T05:10:00Z",
        "is_time_estimated": False,
        "status": None,
        "emoji": None,
        "text": "Boshqa raqami 00 000 00 09, ertaga keladi",
        "operator": {"id": world.aziza, "name": "Aziza"},
        "is_operator_inferred": False,
        "author": None,
        "removed_at": None,
        "is_counted": True,
    }
    assert (reaction["kind"], reaction["status"], reaction["emoji"]) == ("reaction", "keladi", "👍")


def test_other_applications_of_the_person(rahbar: Panel, world: World) -> None:
    first, second = (rahbar.get(f"/leads/{i}") for i in (world.dilnoza, world.again))
    assert first["other_applications"] == [
        {
            "id": world.again,
            "received_at": "2026-12-21T04:30:00Z",
            "course": {"id": world.smm, "name": "SMM"},
            "raw_course": None,
            "status": "keladi",
        }
    ]
    assert [other["id"] for other in second["other_applications"]] == [world.dilnoza]
    assert [number["number"] for number in second["phones"]] == [phone(1), phone(9)]
    assert second["extra_courses"] == [{"id": world.massaj, "name": "Massaj"}]
    assert rahbar.get(f"/leads/{world.bek}")["other_applications"] == []


def test_third_application_knows_both_others(db: Session, rahbar: Panel, world: World) -> None:
    third = make_lead(db, received_at=tashkent("2026-12-22", "14:30"), phones=[phone(1)])
    refresh(db)
    others = rahbar.get(f"/leads/{third.id}")["other_applications"]
    assert [other["id"] for other in others] == [world.dilnoza, world.again]


def test_events_by_strangers_and_events_that_do_not_count(rahbar: Panel, world: World) -> None:
    stranger = rahbar.get(f"/leads/{world.vali}")["events"][1]
    assert (stranger["operator"], stranger["author"], stranger["is_counted"]) == (
        None,
        "+998 00 000 00 77",
        True,
    )
    detail = rahbar.get(f"/leads/{world.nodira}")
    assert [(event["operator"]["name"], event["is_counted"]) for event in detail["events"]] == [
        ("Aziza", True),
        ("Rahbar", False),
    ]
    assert detail["lead"]["comments"] == 0  # the only comment is by the owner


def test_marks_of_the_history(db: Session, rahbar: Panel, world: World) -> None:
    """A reaction from a channel export: nobody knows when it was set; later it was taken off."""
    make_event(
        db,
        db.get_one(Lead, world.bek),
        LeadStatus.KELADI,
        operator=db.get_one(Operator, world.aziza),
        time_estimated=True,
        operator_inferred=True,
        removed_at=tashkent("2026-12-22", "14:30"),
    )
    refresh(db)
    detail = rahbar.get(f"/leads/{world.bek}")
    (event,) = detail["events"]
    assert (event["is_time_estimated"], event["is_operator_inferred"]) == (True, True)
    assert event["removed_at"] == "2026-12-22T09:30:00Z"
    assert (detail["lead"]["status"], detail["lead"]["is_processed"]) == (None, True)
    assert (detail["first_response_at"], detail["first_response_sec"]) == (None, None)


def test_facts_from_the_voucher_system(rahbar: Panel, world: World) -> None:
    match = rahbar.get(f"/leads/{world.dilnoza}")["match"]
    citizen = match.pop("citizen")
    assert match == {
        "is_found": True,
        "to_check": False,
        "rule": "Q1",
        "flags": [],
        "similarity": 1.0,
        "others": 0,
        "has_same_phone": True,
        "reason": None,
    }
    assert citizen == {
        "full_name": "Karimova Dilnoza Alisher qizi",
        "raw_name": "Каримова Дилноза Алишер қизи",
        "phones": [phone(1)],
        "district": {"id": world.yunusobod, "name": "Yunusobod", "region": "Toshkent shahri"},
        "raw_district": "Юнусобод тумани",
        "institution": "Тошкент таълим академияси",
        "course": {"id": world.massaj, "name": "Massaj"},
        "raw_direction": "Массаж",
        "status": "oqiyapti",
        "raw_status": "Ўқимоқда",
        "added_on": "2026-08-20",
        "voucher_on": "2026-09-01",
        "group": {"id": citizen["group"]["id"], "code": "MAS-01"},
    }


def test_unrecognised_card_can_be_opened(rahbar: Panel, world: World) -> None:
    detail = rahbar.get(f"/leads/{world.unread}")
    assert (detail["parse_state"], detail["match"], detail["phones"]) == ("unrecognized", None, [])


def test_unknown_lead(rahbar: Panel, world: World) -> None:
    assert rahbar.refused("/leads/999999") == (404, "not_found", {})
    for wrong in ("0", "abc", str(2**31)):
        assert rahbar.status(f"/leads/{wrong}") == 422


# ----------------------------------------------------------------------------------------- for an operator
def test_operator_opens_only_leads_he_has_worked_on(aziza: Panel, world: World) -> None:
    assert _ids(aziza) == [world.nodira, world.again, world.dilnoza]
    for lead_id in (world.dilnoza, world.again, world.nodira, world.earlier):
        assert aziza.get(f"/leads/{lead_id}")["lead"]["id"] == lead_id
    for lead_id in (world.vali, world.malika_lead, world.jasur, world.unread, 999_999):
        assert aziza.refused(f"/leads/{lead_id}") == (404, "not_found", {})


def test_operator_whose_work_is_not_counted_has_no_leads(open_panel: OpenPanel, world: World) -> None:
    """He has written under `nodira`, but his list and the single leads follow one rule."""
    owner = open_panel(Role.OPERATOR, operator_id=world.owner)
    assert _ids(owner) == []
    assert owner.refused(f"/leads/{world.nodira}") == (404, "not_found", {})


def test_operator_is_not_led_to_leads_of_others(db: Session, aziza: Panel, world: World) -> None:
    make_lead(db, received_at=tashkent("2026-12-22", "14:30"), phones=[phone(1)])  # nobody has touched it
    refresh(db)
    others = aziza.get(f"/leads/{world.dilnoza}")["other_applications"]
    assert [other["id"] for other in others] == [world.again]


def test_operator_sees_masked_numbers_everywhere(aziza: Panel, world: World) -> None:
    masked = "+998 00 *** ** 01"
    assert [row["phone"] for row in aziza.get("/leads")["items"]] == ["+998 00 *** ** 06", masked, masked]
    detail = aziza.get(f"/leads/{world.dilnoza}")
    assert detail["lead"]["phone"] == detail["phones"][0]["number"] == masked
    hidden = CARD.replace("00 000 00 01, +998(00)000-00-09", "00 *** ** 01, +998(00)***-**-09")
    assert detail["raw_text"] == hidden != CARD
    assert detail["events"][0]["text"] == "Boshqa raqami 00 *** ** 09, ertaga keladi"
    assert detail["match"]["citizen"]["phones"] == [masked]


def test_no_text_gives_a_number_away(db: Session, aziza: Panel, rahbar: Panel, world: World) -> None:
    """People write numbers everywhere. Whoever adds one more text to the answers adds it here, too."""
    number = "00 111 22 33"
    first, second = db.get_one(Lead, world.dilnoza), db.get_one(Lead, world.again)
    first.raw_text = first.raw_course = first.raw_district = f"yozing: {number}"
    second.raw_course = second.raw_district = f"yozing: {number}"
    make_event(db, first, text=f"boshqa raqam {number}", raw_actor=f"Lola {number}")
    citizen = db.scalars(select(VoucherCitizen).order_by(VoucherCitizen.id)).first()
    assert citizen
    for name in ("raw_name", "raw_district", "institution", "raw_direction", "raw_status"):
        setattr(citizen, name, f"Каримова {number}")
    db.commit()
    for path in ("/leads", f"/leads/{first.id}"):
        assert number in str(rahbar.get(path))
        assert number not in str(aziza.get(path))
    assert str(aziza.get(f"/leads/{first.id}")).count("00 *** ** 33") == 11


def test_numbers_that_are_not_valid_are_masked_too(db: Session, aziza: Panel, world: World) -> None:
    for lead_id in (world.jasur, world.unread):
        make_event(db, db.get_one(Lead, lead_id), operator=db.get_one(Operator, world.aziza))
    refresh(db)
    assert aziza.get(f"/leads/{world.jasur}")["phones"][0]["number"] == "00 *** *2 3"
    (card,) = aziza.get("/leads", unrecognized=True)["items"]
    assert card["excerpt"] == "YANGI ARIZA +998 00 ***-**-08 ga yozing"


def test_operator_has_to_know_the_whole_number_to_search_for_it(aziza: Panel, world: World) -> None:
    """Otherwise the hidden digits could be found out one after the other."""
    assert _ids(aziza, q="00 000 00 06") == _ids(aziza, q="+998 (00) 000-00-06") == [world.nodira]
    assert _ids(aziza, q="nodira 000000006") == [world.nodira]
    for part in ("06", "000 00 06", "998 00 000 00 0", "0000006"):
        assert _ids(aziza, q=part) == []
    assert _ids(aziza, q="dilnoza") == [world.again, world.dilnoza]
