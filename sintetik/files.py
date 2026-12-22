"""Writes the synthetic world in the shape of the real exports, so demos go through the real importers."""

from __future__ import annotations

import csv
import json
import random
from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font

from sintetik.catalog import COURSES, DISTRICTS, EMOJI, OPERATORS
from sintetik.people import messy_phone, to_cyrillic
from sintetik.world import GROUP_HOURS, SyntheticLead, World

CHANNEL_ID = 1000000001
GROUP_ID = 1000000002
CHANNEL_NAME = "TA lidlar (sintetik)"
OPERATOR_IDS = tuple(7_000_000_001 + i for i in range(len(OPERATORS)))


def write_all(world: World, folder: Path) -> list[Path]:
    """Create one file per import type; returns their paths in the order they should be imported."""
    folder.mkdir(parents=True, exist_ok=True)
    return [
        write_telegram_channel(world, folder / "telegram-kanal.json"),
        write_telegram_group(world, folder / "telegram-guruh.json"),
        write_sheet(world, folder / "kursga-yozilganlar.xlsx"),
        write_vouchers(world, folder / "vaucherlar.xlsx"),
        write_attendance(world, folder / "davomat.xlsx"),
        write_ads(world, folder / "reklama-sarfi.csv"),
    ]


# --- Telegram Desktop JSON --------------------------------------------------------------------------


def _stamp(at: datetime) -> dict[str, str]:
    return {"date": at.strftime("%Y-%m-%dT%H:%M:%S"), "date_unixtime": str(int(at.timestamp()))}


def _text(text: str) -> dict[str, Any]:
    return {"text": text, "text_entities": [{"type": "plain", "text": text}]}


def _last_reactions(lead: SyntheticLead) -> dict[int, tuple[str, datetime]]:
    """Telegram keeps only the latest reaction of every person."""
    return {e.operator: (e.status, e.at) for e in lead.events if e.status}


def write_telegram_channel(world: World, path: Path) -> Path:
    """The channel: posts only, reactions as bare counters (channels do not reveal who reacted)."""
    created = world.leads[0].at - timedelta(days=30)
    messages: list[dict[str, Any]] = [
        {
            "id": 1,
            "type": "service",
            **_stamp(created),
            "actor": CHANNEL_NAME,
            "actor_id": f"channel{CHANNEL_ID}",
            "action": "create_channel",
            "title": CHANNEL_NAME,
            "text": "",
            "text_entities": [],
        }
    ]
    messages += [
        {
            "id": lead.message_id,
            "type": "message",
            **_stamp(lead.at),
            "from": CHANNEL_NAME,
            "from_id": f"channel{CHANNEL_ID}",
            **_text(lead.text),
        }
        for lead in world.leads
    ]
    return _dump(path, CHANNEL_NAME, "private_channel", CHANNEL_ID, messages)


def write_telegram_group(world: World, path: Path) -> Path:
    """The linked discussion group: automatic copies of the posts, comments and reactions with names."""
    entries: list[tuple[datetime, int, dict[str, Any]]] = []
    for lead in world.leads:
        post: dict[str, Any] = {
            "from": CHANNEL_NAME,
            "from_id": f"channel{CHANNEL_ID}",
            "forwarded_from": CHANNEL_NAME,
            "forwarded_from_id": f"channel{CHANNEL_ID}",
            "saved_from": CHANNEL_NAME,
            **_text(lead.text),
        }
        if reactions := _reactions(lead):
            post["reactions"] = reactions
        entries.append((lead.at + timedelta(seconds=1), lead.message_id, post))
        entries += [
            (
                event.at,
                lead.message_id,
                {
                    "from": OPERATORS[event.operator][0],
                    "from_id": f"user{OPERATOR_IDS[event.operator]}",
                    "reply_to": lead.message_id,
                    **_text(event.comment),
                },
            )
            for event in lead.events
            if event.comment
        ]
    entries.sort(key=lambda entry: entry[0])
    messages: list[dict[str, Any]] = []
    group_ids: dict[int, int] = {}
    for number, (at, channel_message, body) in enumerate(entries, 5000):
        if "forwarded_from" in body:
            group_ids[channel_message] = number
        elif body.pop("reply_to", None) is not None:
            body = {"reply_to_message_id": group_ids[channel_message], **body}
        messages.append({"id": number, "type": "message", **_stamp(at), **body})
    return _dump(path, "TA lidlar muhokamasi (sintetik)", "private_supergroup", GROUP_ID, messages)


def _reactions(lead: SyntheticLead) -> list[dict[str, Any]]:
    """One entry per emoji; people are named with the latest first and only with a local date."""
    people: dict[str, list[tuple[datetime, int]]] = {}
    for operator, (status, at) in _last_reactions(lead).items():
        people.setdefault(EMOJI[status], []).append((at, operator))
    return [
        {
            "type": "emoji",
            "count": len(own),
            "emoji": emoji,
            "recent": [
                {
                    "from": OPERATORS[operator][0],
                    "from_id": f"user{OPERATOR_IDS[operator]}",
                    "date": at.strftime("%Y-%m-%dT%H:%M:%S"),
                }
                for at, operator in sorted(own, reverse=True)
            ],
        }
        for emoji, own in people.items()
    ]


def _dump(path: Path, name: str, kind: str, chat_id: int, messages: list[dict[str, Any]]) -> Path:
    document = {"name": name, "type": kind, "id": chat_id, "messages": messages}
    path.write_text(json.dumps(document, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


# --- tables -----------------------------------------------------------------------------------------


def _save_table(
    path: Path, sheets: Iterable[tuple[str, Sequence[str], Sequence[str], Iterable[Sequence[Any]]]]
) -> Path:
    """Write sheets given as (title, lines above the header, header, rows)."""
    book = Workbook(write_only=True)
    for title, preamble, header, rows in sheets:
        sheet = book.create_sheet(title)
        for line in preamble:
            sheet.append([line])
        cells = []
        for text in header:
            cell = _cell(sheet, text)
            cells.append(cell)
        sheet.append(cells)
        for row in rows:
            sheet.append(list(row))
    book.save(path)
    return path


def _cell(sheet: Any, text: str) -> Any:
    cell = WriteOnlyCell(sheet, value=text)
    cell.font = Font(bold=True)
    return cell


def write_sheet(world: World, path: Path) -> Path:
    """The "Kursga yozilganlar" sheet: people who said they would come, typed in by hand."""
    rng = random.Random(world.config.seed + 1)
    in_system = {c.person.id for c in world.citizens if c.is_ours}
    rows: list[tuple[Any, ...]] = []
    for lead in world.leads:
        if lead.person is None or lead.final_status != "keladi" or rng.random() < 0.35:
            continue
        person = lead.person
        name = person.official_name if rng.random() < 0.6 else f"{person.last} {person.first}"
        note = (
            rng.choice(("vaucher olgan", "tizimga kiritildi", ""))
            if person.id in in_system
            else rng.choice(("", "ariza berishi kerak"))
        )
        course = COURSES[person.courses[0]].name
        rows.append((len(rows) + 1, name, messy_phone(rng, person.phone), course, note))
    header = ("№", "F.I.Sh.", "Telefon raqami", "Tanlagan kursi", "Vaucher bo'yicha izoh")
    return _save_table(path, [("Kursga yozilganlar", (), header, rows)])


def write_vouchers(world: World, path: Path) -> Path:
    """The citizens' applications list with Cyrillic headings and a title above the table."""
    rng = random.Random(world.config.seed + 2)
    header = (
        "Т/р", "Ариза рақами", "Фуқаронинг Ф.И.Ш.", "Телефон рақами", "Туман (шаҳар)", "Таълим муассасаси",
        "Йўналиш", "Ҳолати", "Тизимга қўшилган сана", "Ваучер берилган сана", "Гуруҳ рақами",
    )  # fmt: skip
    rows = []
    for number, citizen in enumerate(world.citizens, 1):
        name = to_cyrillic(citizen.person.official_name)
        rows.append(
            (
                number,
                citizen.application_no,
                name.upper() if rng.random() < 0.4 else name,
                f"+998{citizen.phone}" if citizen.phone else None,
                DISTRICTS[citizen.person.district].cyrillic,
                citizen.institution,
                COURSES[citizen.course].direction,
                citizen.status,
                citizen.added_on.strftime("%d.%m.%Y"),
                citizen.voucher_on.strftime("%d.%m.%Y") if citizen.voucher_on else None,
                citizen.group.code if citizen.group else None,
            )
        )
    title = "Касб-ҳунарга ўқитиш ваучерлари (Фуқаролар аризалари)"
    return _save_table(path, [("Рўйхат", (title, ""), header, rows)])


def write_attendance(world: World, path: Path) -> Path:
    """Groups on the first sheet, then one sheet per month: a row per student, a column per lesson day."""
    today = world.config.end
    groups = [
        (
            group.code,
            COURSES[group.course].direction,
            group.start.strftime("%d.%m.%Y"),
            group.lesson_days[-1].strftime("%d.%m.%Y"),
            GROUP_HOURS,
            len(group.held_days(today)) * 4,
        )
        for group in world.groups
    ]
    group_header = (
        "Гуруҳ рақами",
        "Йўналиш",
        "Бошланган сана",
        "Тугаш санаси",
        "Режадаги соат",
        "Ўтилган соат",
    )
    sheets: list[tuple[str, Sequence[str], Sequence[str], Iterable[Sequence[Any]]]] = [
        ("Гуруҳлар", (), group_header, groups)
    ]
    months = sorted({(day.year, day.month) for group in world.groups for day in group.held_days(today)})
    for year, month in months:
        days = sorted(
            {
                d
                for group in world.groups
                for d in group.held_days(today)
                if (d.year, d.month) == (year, month)
            }
        )
        sheets.append(
            (
                f"{month:02d}.{year}",
                (f"Давомат: {month:02d}.{year}",),
                _month_header(days),
                _month_rows(world, days),
            )
        )
    return _save_table(path, sheets)


def _month_header(days: Sequence[date]) -> tuple[str, ...]:
    return ("Т/р", "Гуруҳ рақами", "Ф.И.Ш.", *(day.strftime("%d.%m.%Y") for day in days), "Жами соат")


def _month_rows(world: World, days: Sequence[date]) -> Iterable[Sequence[Any]]:
    number = 0
    for group in world.groups:
        held = set(group.held_days(world.config.end)) & set(days)
        if not held:
            continue
        for member in group.members:
            number += 1
            hours = [member.attendance.get(day, 0) if day in held else None for day in days]
            yield (
                number,
                group.code,
                to_cyrillic(member.person.official_name),
                *hours,
                sum(h or 0 for h in hours),
            )


def write_ads(world: World, path: Path) -> Path:
    """Meta Ads Manager export, one row per advert and day."""
    header = (
        "Campaign name", "Ad set name", "Ad name", "Day", "Amount spent (USD)", "Impressions", "Link clicks",
        "Results", "Reporting starts", "Reporting ends",
    )  # fmt: skip
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for row in world.ads:
            day = row.day.isoformat()
            writer.writerow(
                (
                    row.campaign,
                    row.ad_set,
                    row.ad,
                    day,
                    f"{row.spend:.2f}",
                    row.impressions,
                    row.clicks,
                    row.leads,
                    day,
                    day,
                )
            )
    return path
