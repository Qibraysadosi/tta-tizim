"""One week of a small training centre, worked out by hand: Monday 7 to Sunday 13 December 2026.

lead    arrived           name              course       district   source  what happened
olim    Sat  7 Nov 10:00  Ergashev Olim     Massaj       Yunusobod  meta    -
anvar   Tue  1 Dec 10:00  Toshev Anvar      Massaj       Yunusobod  meta    10:30 Aziza "keladi"
lola    Wed  2 Dec 10:00  Nazarova Lola     Massaj       Chilonzor  meta    10:30 Malika "ko'tarmadi"
umid    Sun  6 Dec 10:00  Qodirov Umid      Vizaj        Yunusobod  meta    -
---------------------------------------------------------------------------------------------------------
dilnoza Mon  7 Dec 10:00  Karimova Dilnoza  Massaj       Yunusobod  meta    10:20 Aziza "keladi";
                                                                            Tue 12:00 a stranger writes
vali    Mon  7 Dec 11:00  Aliyev Vali       SMM          Chilonzor  site    11:40 Malika "ko'tarmadi"
again   Mon  7 Dec 12:00  Karimova Dilnoza  SMM          Yunusobod  meta    12:10 Aziza "keladi"
jasur   Tue  8 Dec 10:00  Olimov Jasur      Massaj       Yunusobod  meta    11:00 Aziza writes
nodira  Wed  9 Dec 17:00  Rahimova Nodira   SMM          Yunusobod  site    Thu 10:00 Malika "rad etdi"
bek     Fri 11 Dec 09:00  Sodiqov Bek       ingliz tili  -          meta    -
---------------------------------------------------------------------------------------------------------
komil   Mon 14 Dec 09:00  Yusupov Komil     Massaj       Yunusobod  meta    -

In the voucher system: Anvar and Dilnoza (are studying), Vali (has finished), Nodira (to be checked).
Adverts: 6 $ on 1 December, 10 $ on the 7th, 5 $ on the 8th, 3 $ on the 10th; then the report ends.
Students: Aliyeva has 50 of 120 hours of a finished group; in a group with 90 hours held Boboyev has 20 hours
(cannot reach 60 any more) and Choriyev 40 (will not at this pace). The group of Eshonov ended in October,
so he is not in the numbers of today. Olim came one day before "the last 30 days" of 7 December.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple

from sqlalchemy.orm import Session

from app.models import ImportBatch, Organization
from app.models.enums import (
    ImportKind,
    ImportStatus,
    LeadStatus,
    MatchFlag,
    MatchRule,
    SourceCode,
    VoucherStatus,
)
from app.services.app_settings import AppSettings
from app.services.duplicates import link_duplicates
from app.services.leads_state import refresh_leads
from app.services.metrics.daily import rebuild_daily
from app.services.metrics.filters import Filters
from tests.factories import (
    make_ad,
    make_attendance,
    make_citizen,
    make_course,
    make_district,
    make_event,
    make_group,
    make_lead,
    make_match,
    make_operator,
    phone,
    tashkent,
)

SETTINGS = AppSettings()
WEEK = Filters(date(2026, 12, 7), date(2026, 12, 13))
MONDAY = WEEK.first


class World(NamedTuple):
    massaj: int
    smm: int
    vizaj: int
    yunusobod: int
    chilonzor: int
    aziza: int
    malika: int


def december(day: int, clock: str) -> datetime:
    return tashkent(date(2026, 12, day), clock)


def build_world(db: Session) -> World:
    db.add(Organization(name="Sinov akademiyasi", short_name="SA"))
    massaj, smm, vizaj = (make_course(db, name).id for name in ("Massaj", "SMM", "Vizaj"))
    yunusobod, chilonzor = make_district(db, "Yunusobod").id, make_district(db, "Chilonzor").id
    aziza, malika = make_operator(db, "Aziza"), make_operator(db, "Malika")
    keladi, kotarmadi, site = LeadStatus.KELADI, LeadStatus.KOTARMADI, SourceCode.SITE

    november = tashkent(date(2026, 11, 7), "10:00")
    make_lead(db, "Ergashev Olim", received_at=november, course_id=massaj, district_id=yunusobod)
    anvar = make_lead(
        db, "Toshev Anvar", received_at=december(1, "10:00"), course_id=massaj, district_id=yunusobod
    )
    make_event(db, anvar, keladi, operator=aziza)
    lola = make_lead(
        db, "Nazarova Lola", received_at=december(2, "10:00"), course_id=massaj, district_id=chilonzor
    )
    make_event(db, lola, kotarmadi, operator=malika)
    make_lead(db, "Qodirov Umid", received_at=december(6, "10:00"), course_id=vizaj, district_id=yunusobod)

    dilnoza = make_lead(
        db,
        "Karimova Dilnoza",
        received_at=december(7, "10:00"),
        phones=[phone(1), phone(9)],
        course_id=massaj,
        district_id=yunusobod,
    )
    make_event(db, dilnoza, keladi, operator=aziza, occurred_at=december(7, "10:20"))
    make_event(db, dilnoza, occurred_at=december(8, "12:00"), text="keldi", raw_actor="Begona")
    vali = make_lead(
        db,
        "Aliyev Vali",
        received_at=december(7, "11:00"),
        phones=[phone(2)],
        source=site,
        course_id=smm,
        district_id=chilonzor,
    )
    make_event(db, vali, kotarmadi, operator=malika, occurred_at=december(7, "11:40"))
    again = make_lead(
        db,
        "Karimova Dilnoza",
        received_at=december(7, "12:00"),
        phones=[phone(1)],
        course_id=smm,
        extra_course_ids=[massaj],
        district_id=yunusobod,
    )
    make_event(db, again, keladi, operator=aziza, occurred_at=december(7, "12:10"))
    jasur = make_lead(
        db, "Olimov Jasur", received_at=december(8, "10:00"), course_id=massaj, district_id=yunusobod
    )
    make_event(db, jasur, operator=aziza, occurred_at=december(8, "11:00"), text="ertaga aytadi")
    nodira = make_lead(
        db,
        "Rahimova Nodira",
        received_at=december(9, "17:00"),
        phones=[phone(5)],
        source=site,
        course_id=smm,
        district_id=yunusobod,
    )
    make_event(db, nodira, LeadStatus.RAD_ETDI, operator=malika, occurred_at=december(10, "10:00"))
    make_lead(db, "Sodiqov Bek", received_at=december(11, "09:00"), raw_course="ingliz tili")
    make_lead(db, "Yusupov Komil", received_at=december(14, "09:00"), course_id=massaj, district_id=yunusobod)

    studying = make_citizen(db, "Тошев Анвар", status_code=VoucherStatus.OQIYAPTI)
    make_match(db, anvar, studying, rule=MatchRule.Q1)
    student = make_citizen(db, "Каримова Дилноза Алишер қизи", status_code=VoucherStatus.OQIYAPTI)
    make_match(db, dilnoza, student, rule=MatchRule.Q1)
    make_match(db, again, student, rule=MatchRule.Q1)
    make_match(
        db, vali, make_citizen(db, "Алиев Вали", status_code=VoucherStatus.TUGATGAN), rule=MatchRule.Q2A
    )
    unsure = make_citizen(db, "Содиқова Нодира", status_code=VoucherStatus.BERILGAN)
    flags = [MatchFlag.CHECK, MatchFlag.MULTIPLE]
    make_match(db, nodira, unsure, rule=MatchRule.Q3, flags=flags)
    make_match(db, jasur)

    for day, spend in ((1, "6.00"), (7, "10.00"), (8, "5.00"), (10, "3.00")):
        make_ad(db, date(2026, 12, day), spend)
    finished = make_group(db, "MAS-01", course_id=massaj, held_hours=120)
    running = make_group(db, "SMM-01", course_id=smm, held_hours=90)
    for name, group, hours in (
        ("Aliyeva Aziza", finished, "50"),
        ("Azimov Botir", finished, "60"),
        ("Boboyev Bek", running, "20"),
        ("Choriyev Davron", running, "40"),
    ):
        make_attendance(db, make_citizen(db, name, group_id=group.id), date(2026, 12, 10), hours)
    former = make_group(db, "MAS-00", course_id=massaj, held_hours=120)
    make_attendance(db, make_citizen(db, "Eshonov Eldor", group_id=former.id), date(2026, 10, 1), "10")
    refresh(db)
    return World(massaj, smm, vizaj, yunusobod, chilonzor, aziza.id, malika.id)


def end_group_history(db: Session, until: datetime) -> None:
    """The discussion group was exported at this moment for the last time; the channel goes on."""
    chat = {"id": "1", "type": "private_supergroup", "last_at": until.isoformat()}
    values = {"file_name": "result.json", "sha256": "0", "summary": {"chats": [chat]}}
    db.add(ImportBatch(kind=ImportKind.TELEGRAM, status=ImportStatus.DONE, **values))
    db.commit()


def refresh(db: Session) -> None:
    """What follows an import. The matches of this world are set by hand and stay as they are."""
    db.flush()
    refresh_leads(db, SETTINGS)
    link_duplicates(db)
    rebuild_daily(db, SETTINGS)
    db.commit()
    db.expire_all()
