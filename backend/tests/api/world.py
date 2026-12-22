"""A small call centre in December 2026 for the tests of the pages; the numbers are worked out by hand.

It is Tuesday the 22nd, 15:00. The latest thing the database knows about happened at 14:00.

lead     arrived           name              course       district    source  what happened
earlier  Tue 10 Nov 10:00  Toshev Anvar      Massaj       Yunusobod   meta    10:30 Aziza "keladi"
dilnoza  Mon 14 Dec 10:00  Karimova Dilnoza  Massaj       Yunusobod   meta    10:10 Aziza writes,
                                                                              10:30 "keladi"
vali     Tue 15 Dec 10:00  Aliyev Vali       SMM          Chilonzor   site    11:00 Malika "keladi";
                                                                              Wed 09:00 a stranger writes
again    Mon 21 Dec 09:30  Karimova Dilnoza  SMM          Yunusobod   meta    10:00 Malika "ko'tarmadi";
                                                                              Tue 10:00 Aziza "keladi"
malika   Mon 21 Dec 17:30  Malika            Massaj       -           meta    -
jasur    Tue 22 Dec 09:00  Olimov Jasur      ingliz tili  Chilonzor   meta    -
nodira   Tue 22 Dec 11:30  Rahimova Nodira   Massaj       Yunusobod   site    12:00 Aziza "rad etdi";
                                                                              14:00 the owner writes
bek      Tue 22 Dec 13:00  Sodiqov Bek       SMM          metro oldi  meta    -
unread   Tue 22 Dec 13:30  a text that nobody understands

What the owner does is not counted. "ingliz tili" and "metro oldi" are in no dictionary.

In the voucher system: Dilnoza (is studying), Vali (has finished), Anvar (the phone of Bek is his), another
Nodira with a fresh voucher for Massaj (Q3, to be checked), and a Malika who was added long ago.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple

from sqlalchemy.orm import Session

from app.models import LeadPhone
from app.models.enums import LeadStatus, ParseState, SourceCode, VoucherStatus
from app.services.app_settings import AppSettings
from app.services.duplicates import link_duplicates
from app.services.leads_state import refresh_leads
from app.services.matching import recompute_matches
from app.services.metrics.daily import rebuild_daily
from tests.factories import (
    make_citizen,
    make_course,
    make_district,
    make_event,
    make_group,
    make_lead,
    make_operator,
    make_source,
    phone,
    tashkent,
)

SETTINGS = AppSettings()
TODAY = date(2026, 12, 22)
NOW = tashkent(TODAY, "15:00")
AS_OF = "2026-12-22T09:00:00Z"  # 14:00 in Tashkent

CARD = """Ism: Karimova Dilnoza
Telefon raqami: 00 000 00 01, +998(00)000-00-09
Yoshi: 24
tumani: Yunusobod
kurs: massaj"""


class World(NamedTuple):
    massaj: int
    smm: int
    yunusobod: int
    chilonzor: int
    meta: int
    site: int
    aziza: int
    malika: int
    owner: int
    # leads
    earlier: int
    dilnoza: int
    vali: int
    again: int
    malika_lead: int
    jasur: int
    nodira: int
    bek: int
    unread: int


def december(day: int, clock: str) -> datetime:
    return tashkent(date(2026, 12, day), clock)


def build_world(db: Session) -> World:
    massaj, smm = make_course(db, "Massaj").id, make_course(db, "SMM").id
    yunusobod, chilonzor = make_district(db, "Yunusobod").id, make_district(db, "Chilonzor").id
    aziza, malika = make_operator(db, "Aziza"), make_operator(db, "Malika")
    owner = make_operator(db, "Rahbar", counts_in_reports=False)
    keladi, site = LeadStatus.KELADI, SourceCode.SITE

    earlier = make_lead(
        db,
        "Toshev Anvar",
        received_at=tashkent("2026-11-10", "10:00"),
        phones=[phone(11)],
        course_id=massaj,
        district_id=yunusobod,
    )
    make_event(db, earlier, keladi, operator=aziza)
    dilnoza = make_lead(
        db,
        "Karimova Dilnoza",
        received_at=december(14, "10:00"),
        phones=[phone(1)],
        course_id=massaj,
        raw_course="massaj",
        district_id=yunusobod,
        raw_district="Yunusobod",
        age=24,
        raw_text=CARD,
    )
    comment = "Boshqa raqami 00 000 00 09, ertaga keladi"
    make_event(db, dilnoza, operator=aziza, occurred_at=december(14, "10:10"), text=comment)
    make_event(db, dilnoza, keladi, operator=aziza, occurred_at=december(14, "10:30"), emoji="👍")
    vali = make_lead(
        db,
        "Aliyev Vali",
        received_at=december(15, "10:00"),
        phones=[phone(2)],
        source=site,
        course_id=smm,
        district_id=chilonzor,
        age=16,
    )
    make_event(db, vali, keladi, operator=malika, occurred_at=december(15, "11:00"))
    make_event(
        db,
        vali,
        occurred_at=december(16, "09:00"),
        text="keldi",
        raw_actor="+998 00 000 00 77",
        raw_actor_id="77",
    )
    again = make_lead(
        db,
        "Дилноза Каримова",
        received_at=december(21, "09:30"),
        phones=[phone(1), phone(9)],
        course_id=smm,
        extra_course_ids=[massaj],
        district_id=yunusobod,
    )
    make_event(db, again, LeadStatus.KOTARMADI, operator=malika, occurred_at=december(21, "10:00"))
    make_event(db, again, keladi, operator=aziza, occurred_at=december(22, "10:00"))
    malika_lead = make_lead(
        db, "Malika", received_at=december(21, "17:30"), phones=[phone(4)], course_id=massaj
    )
    jasur = make_lead(
        db, "Olimov Jasur", received_at=december(22, "09:00"), raw_course="ingliz tili", district_id=chilonzor
    )
    db.add(LeadPhone(lead_id=jasur.id, raw="00 111 22 3", is_primary=True))
    nodira = make_lead(
        db,
        "Rahimova Nodira",
        received_at=december(22, "11:30"),
        phones=[phone(6)],
        source=site,
        course_id=massaj,
        district_id=yunusobod,
    )
    make_event(db, nodira, LeadStatus.RAD_ETDI, operator=aziza, occurred_at=december(22, "12:00"))
    make_event(db, nodira, operator=owner, occurred_at=december(22, "14:00"), text="qayta qo'ng'iroq qiling")
    bek = make_lead(
        db,
        "Sodiqov Bek",
        received_at=december(22, "13:00"),
        phones=[phone(7)],
        course_id=smm,
        raw_district="metro oldi",
    )
    unread = make_lead(
        db,
        "",
        received_at=december(22, "13:30"),
        parse_state=ParseState.UNRECOGNIZED,
        raw_text="YANGI ARIZA\n+998 00 000-00-08 ga yozing",
    )

    group = make_group(db, "MAS-01", course_id=massaj)
    make_citizen(
        db,
        phones=[phone(1)],
        course_id=massaj,
        raw_direction="Массаж",
        district_id=yunusobod,
        raw_district="Юнусобод тумани",
        institution="Тошкент таълим академияси",
        status_code=VoucherStatus.OQIYAPTI,
        raw_status="Ўқимоқда",
        added_on=date(2026, 8, 20),
        voucher_on=date(2026, 9, 1),
        group_id=group.id,
    )
    make_citizen(db, "Алиев Вали Карим ўғли", course_id=smm, status_code=VoucherStatus.TUGATGAN)
    make_citizen(db, "Тошев Анвар", phones=[phone(7)])
    make_citizen(
        db,
        "Содиқова Нодира",
        course_id=massaj,
        status_code=VoucherStatus.BERILGAN,
        voucher_on=date(2026, 9, 1),
    )
    make_citizen(db, "Ҳасанова Малика", added_on=date(2026, 7, 1))
    refresh(db)
    return World(
        massaj=massaj,
        smm=smm,
        yunusobod=yunusobod,
        chilonzor=chilonzor,
        meta=make_source(db).id,
        site=make_source(db, site).id,
        aziza=aziza.id,
        malika=malika.id,
        owner=owner.id,
        earlier=earlier.id,
        dilnoza=dilnoza.id,
        vali=vali.id,
        again=again.id,
        malika_lead=malika_lead.id,
        jasur=jasur.id,
        nodira=nodira.id,
        bek=bek.id,
        unread=unread.id,
    )


def refresh(db: Session) -> None:
    """What follows every import: lead state, repeated applications, matches, daily counters."""
    db.flush()
    refresh_leads(db, SETTINGS)
    link_duplicates(db)
    recompute_matches(db, SETTINGS.matching)
    rebuild_daily(db, SETTINGS)
    db.commit()
    db.expire_all()
