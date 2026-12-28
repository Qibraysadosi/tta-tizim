"""A very small training centre: files for all importers, dictionaries that do not know everything in them.

Every person is invented, every phone is from the non-existent +998 00 range.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models import (
    AdSpend,
    Attendance,
    KpiDaily,
    Lead,
    LeadEvent,
    LeadPhone,
    Match,
    Operator,
    Organization,
    SheetEnrollment,
    VoucherCitizen,
    VoucherGroup,
)
from app.models.enums import SourceCode
from tests.factories import make_course, make_district, make_operator, make_source
from tests.importers.helpers import HEADER, workbook, xlsx
from tests.leads.exports import AZIZA, SARDOR, SECOND, THE_GROUP, Channel, Group, encode, reaction

GENERIC = "Toshkent shahri (tuman ko'rsatilmagan)"

CARDS = {
    11: "Ism: Dilnoza Karimova\nTelefon raqami: 00 001 00 00\nYoshi: 24\ntumani: Qo'yliq\nkurs: uqalash",
    # Without labels: only the dictionary can tell that "uqalash" is no part of the name.
    12: "Malika uqalash, 00 002 00 00, Qo'yliq",
    # The same Malika by name and by her second phone, but only when card 12 was read rightly.
    13: "Ism: Malika\nTelefon raqami: 00 003 00 00, 00 002 00 00\ntumani: Yunusobod\nkurs: massaj",
    14: "Ism: Jasur Aliyev\nTelefon raqami: 00 004 00 00\ntumani: Toshkent shahri\nkurs: tikuvchilik, massaj",
    # Two cards of a bot whose words the parser does not know.
    15: "Kimdan: Nodira Rahimova\nBog'lanamiz: 00 005 00 00\nSoha: massaj",
    16: "Chatbotdan xabar\nKimdan: Olim\nSoha: buxgalteriya",
    17: "Ism: Lola Umarova\nTelefon raqami: 00 007 00 00\nkurs: buxgalteriya",
}


def telegram_files() -> list[bytes]:
    """The channel, then the group twice: between the exports one reaction was taken off."""
    channel, group, later = Channel(), Group(), Group()
    for number, text in CARDS.items():
        minute = (number - 11) * 5
        # Nobody is named under a post of the channel.
        nameless = {"reactions": [reaction("👍", count=1)]} if number == 13 else {}
        channel.post(number, minute, text, **nameless)
        reactions = {
            11: [reaction("🆒", (AZIZA, 40)), reaction("👎", (SARDOR, 50))],
            12: [reaction("🔥", (SARDOR, 60))],
            14: [reaction("🤝", (AZIZA, 90))],
        }.get(number, [])
        group.copy(number + 90, minute + SECOND, text, reactions=reactions)
        # Aziza has taken her 🆒 off again.
        later.copy(number + 90, minute + SECOND, text, reactions=reactions[1:] if number == 11 else reactions)
    for chat in (group, later):
        chat.reply(201, 101, 45, "ko'tarmadi", by=AZIZA)
        chat.reply(202, 103, 70, "ertaga keladi", by=SARDOR)
        chat.reply(203, 104, 440, "keyinroq", by=THE_GROUP)
        chat.reply(204, 107, 540, "yozib qo'ydim", by=SARDOR)  # at 19:00, after work
    return [encode(chat) for chat in (channel, group, later)]


SHEET = xlsx(
    HEADER,
    (1, "Karimova Dilnoza Alisher qizi", "+998 00 001-00-00", "uqalash", None),
    (2, "Umarov Said", "00 009 00 00", "Tikuvchilik va massaj", None),
    (3, "Rahimov Bek", "00 010 00 00", "Buxgalteriya", None),
)

OURS, OTHERS = "Тошкент таълим академияси", "Янги аср ўқув маркази"
VOUCHERS = xlsx(
    ("Касб-ҳунарга ўқитиш ваучерлари (Фуқаролар аризалари)",),
    (),
    (
        "Т/р",
        "Ариза рақами",
        "Фуқаронинг Ф.И.Ш.",
        "Туман (шаҳар)",
        "Таълим муассасаси",
        "Йўналиш",
        "Ҳолати",
        "Тизимга қўшилган сана",
        "Ваучер берилган сана",
        "Гуруҳ рақами",
    ),
    *(
        (number, f"S-{number:05}", name, district, institution, direction, status, "05.10.2026", given, group)
        for number, (name, district, institution, direction, status, given, group) in enumerate(
            (
                # The direction of the first student of a group is its own, this one stays unknown for ever.
                ("Азимов Баҳодир Олим ўғли", "Қўйлиқ", OURS, "Дурадгорлик", "Ўқимоқда", "06.10.2026", "G-1"),
                ("Каримова Дилноза Алишер қизи", "Қўйлиқ", OURS, "Уқалаш", "Ўқимоқда", "06.10.2026", "G-1"),
                ("Собирова Малика Анвар қизи", "Юнусобод", OURS, "Массаж", "Ўқимоқда", "06.10.2026", "G-2"),
                ("Умаров Саид Ботир ўғли", "Юнусобод", OURS, "Тикувчилик", "Янги ариза", None, None),
                ("Алиев Жасур Анвар ўғли", "Чилонзор", OTHERS, "Массаж", "Ўқимоқда", "06.10.2026", None),
            ),
            start=1,
        )
    ),
)

ATTENDANCE = workbook(
    {
        "Davomat": [
            ("Guruh", "F.I.Sh.", "12.10.2026", "13.10.2026"),
            ("G-1", "Karimova Dilnoza Alisher qizi", 4, 4),
            ("G-1", "Sobirov Olim Karim o'g'li", 4, 0),  # not in the voucher list
            ("G-2", "Sobirova Malika Anvar qizi", 4, 4),
        ],
        "Guruhlar": [("Guruh", "Yo'nalish"), ("G-3", "Uqalash")],
    }
)


# Names of campaigns as people write them: the course stands among other words.
ADS = b"""Campaign name,Ad set name,Day,Amount spent (USD),Impressions,Link clicks
MASSAJ_22-45,Buxgalteriya,2026-10-12,3.50,900,20
Lid - Buxgalteriya - oktabr,Toshkent,2026-10-12,2.00,500,9
Lid - Tikuvchilik - oktabr,Toshkent,2026-10-12,1.25,300,4
"""


def fill_dictionaries(db: Session) -> None:
    for code in SourceCode:
        make_source(db, code)
    make_course(db, "Massaj")
    make_course(db, "Buxgalteriya")
    make_district(db, "Yunusobod", name_cyr="Юнусобод")
    make_district(db, "Chilonzor", name_cyr="Чилонзор")
    make_district(db, GENERIC, code="toshkent-sh", aliases=["Toshkent shahri"])
    make_operator(db, "Aziza Call", telegram_id=int(AZIZA.id.removeprefix("user")))
    db.add(Organization(name="Toshkent ta'lim akademiyasi", short_name="TTA", aliases=[]))
    db.commit()


# Everything that an import or a recalculation writes.
RESULTS = (
    Lead,
    LeadPhone,
    LeadEvent,
    SheetEnrollment,
    VoucherCitizen,
    VoucherGroup,
    Attendance,
    AdSpend,
    Match,
    KpiDaily,
)
TIMES_OF_WRITING = {"created_at", "updated_at", "computed_at"}


def everything(db: Session) -> dict[str, list[dict[str, Any]]]:
    """All rows of all results, without the moments when they were written.

    The id of a match is left out, too: a card that can be read only later gets its match later.
    """
    db.expire_all()
    snapshot = {}
    for model in RESULTS:
        table = Base.metadata.tables[model.__tablename__]
        hidden = TIMES_OF_WRITING | ({"id"} if model is Match else set())
        order = (Match.sheet_enrollment_id, Match.lead_id) if model is Match else table.primary_key.columns
        query = select(*(column for column in table.columns if column.name not in hidden)).order_by(*order)
        snapshot[table.name] = [dict(row) for row in db.execute(query).mappings()]
    return snapshot


def operator_id(db: Session, name: str) -> int:
    return db.scalars(select(Operator.id).where(Operator.display_name == name)).one()
