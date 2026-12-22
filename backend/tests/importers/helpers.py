"""Small tables built in memory. All people are invented, all phones are from the unused +998 00 range."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

Rows = Sequence[Sequence[Any]]

HEADER = ("№", "F.I.Sh.", "Telefon raqami", "Tanlagan kursi", "Vaucher bo'yicha izoh")
PEOPLE: Rows = (
    (1, "Karimova Dilnoza Alisher qizi", "+998 00 111-11-11", "Massaj", "vaucher olgan"),
    (2, "Aliyev Vali", "00 222 22 22", "Kompyuter savodxonligi", None),
    (3, "Umarov Said Anvar o'g'li", 998003333333, "Massaj", "ariza berishi kerak"),
)


def excel_time(*parts: int) -> datetime:
    """A date cell; Excel knows no time zones."""
    return datetime(*parts)  # type: ignore[arg-type]  # noqa: DTZ001


def workbook(sheets: Mapping[str, Rows], *, adjust: Callable[[Worksheet], None] | None = None) -> bytes:
    """An XLSX file; `adjust` changes each sheet before it is saved."""
    book = Workbook()
    book.remove(book.worksheets[0])
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(list(row))
        if adjust:
            adjust(sheet)
    target = io.BytesIO()
    book.save(target)
    return target.getvalue()


def xlsx(*rows: Sequence[Any], adjust: Callable[[Worksheet], None] | None = None) -> bytes:
    return workbook({"Varaq": rows}, adjust=adjust)


def csv_file(*rows: Sequence[Any], delimiter: str = ",", encoding: str = "utf-8") -> bytes:
    target = io.StringIO()
    csv.writer(target, delimiter=delimiter).writerows(rows)
    return target.getvalue().encode(encoding)


def save(folder: Path, content: bytes) -> Path:
    """Under a name without an extension, as uploads are stored."""
    path = folder / "yuklama"
    path.write_bytes(content)
    return path


def edit_archive(content: bytes, changes: Mapping[str, Callable[[bytes], bytes]], **new: bytes) -> bytes:
    """The same XLSX file with some parts changed; "__" in the name of a new part stands for "/"."""
    target = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(content)) as source, zipfile.ZipFile(target, "w") as copy:
        for name in source.namelist():
            part = source.read(name)
            changed = changes.get(name, bytes)(part)
            assert name not in changes or changed != part, f"nothing to change in {name}"
            copy.writestr(name, changed, zipfile.ZIP_DEFLATED)
        for name, part in new.items():
            copy.writestr(name.replace("__", "/"), part, zipfile.ZIP_DEFLATED)
    return target.getvalue()


def as_excel_saves(content: bytes) -> bytes:
    """openpyxl writes every text into its cell; Excel and Google Sheets keep them in a shared table."""
    texts: list[bytes] = []

    def share(match: re.Match[bytes]) -> bytes:
        texts.append(match[1])
        return b't="s"><v>%d</v>' % (len(texts) - 1)

    kind = b"application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"
    link = b"http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings"
    shared = edit_archive(
        content,
        {
            "xl/worksheets/sheet1.xml": lambda part: re.sub(
                rb't="inlineStr"><is>(.*?)</is>', share, part, flags=re.DOTALL
            ),
            "[Content_Types].xml": lambda part: part.replace(
                b"</Types>",
                b'<Override PartName="/xl/sharedStrings.xml" ContentType="%s"/></Types>' % kind,
            ),
            "xl/_rels/workbook.xml.rels": lambda part: part.replace(
                b"</Relationships>",
                b'<Relationship Id="rId99" Type="%s" Target="sharedStrings.xml"/></Relationships>' % link,
            ),
        },
    )
    items = b"".join(b"<si>%s</si>" % text for text in texts)
    main = b"http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    return edit_archive(shared, {}, **{"xl__sharedStrings.xml": b'<sst xmlns="%s">%s</sst>' % (main, items)})
