"""Making, listing, downloading and deleting documents over HTTP (TZ 4.8 page 10, 4.10-4.12)."""

from __future__ import annotations

import os
import tempfile
import time
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from openpyxl.worksheet._writer import create_temporary_file
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import permissions
from app.core.permissions import Permission
from app.models import AuditLog, District, ReportFile, User, VoucherCitizen
from app.models.enums import ReportKind, Role
from app.services.exports import documents, storage
from tests.auth.helpers import bearer, error_of
from tests.exports.world import World
from tests.factories import make_attendance, make_citizen, make_group, make_user

WEEK = {"from": "2026-12-07", "to": "2026-12-13"}
WEEKLY: dict[str, Any] = {"kind": "weekly_xlsx", **WEEK}
DAILY: dict[str, Any] = {"kind": "daily_pdf", "day": "2026-12-07"}


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> date:
    """It is Tuesday, 15 December 2026."""
    day = date(2026, 12, 15)
    monkeypatch.setattr(documents, "local_today", lambda: day)
    return day


class Reports:
    """The report endpoints as one signed-in user sees them."""

    def __init__(self, client: TestClient, user: User) -> None:
        self.client, self.user, self.headers = client, user, bearer(user)

    def post(self, order: dict[str, Any]) -> Any:
        return self.client.post("/api/reports", json=order, headers=self.headers)

    def make(self, order: dict[str, Any]) -> dict[str, Any]:
        response = self.post(order)
        assert response.status_code == 201, response.text
        report: dict[str, Any] = response.json()
        return report

    def list(self, **params: Any) -> dict[str, Any]:
        response = self.client.get("/api/reports", params=params, headers=self.headers)
        assert response.status_code == 200, response.text
        page: dict[str, Any] = response.json()
        return page

    def download(self, report: dict[str, Any]) -> Any:
        return self.client.get(f"/api/reports/{report['id']}/file", headers=self.headers)

    def delete(self, report: dict[str, Any]) -> Any:
        return self.client.delete(f"/api/reports/{report['id']}", headers=self.headers)


def signed_in(client: TestClient, db: Session, role: Role, name: str) -> Reports:
    user = make_user(db, role, full_name=name)
    db.commit()
    return Reports(client, user)


@pytest.fixture
def admin(client: TestClient, db: Session) -> Reports:
    return signed_in(client, db, Role.ADMIN, "Sinov Admin")


@pytest.fixture
def rahbar(client: TestClient, db: Session) -> Reports:
    return signed_in(client, db, Role.RAHBAR, "Sinov Rahbar")


@pytest.fixture
def files(data_dir: Path) -> Path:
    return data_dir / "reports"


def trail(db: Session) -> list[tuple[str, str | None, dict[str, Any]]]:
    query = select(AuditLog).where(AuditLog.object_type == "report").order_by(AuditLog.id)
    return [(row.action, row.object_id, row.detail) for row in db.scalars(query)]


# ---------------------------------------------------------------------------------------------- making them
def test_every_kind(rahbar: Reports, world: World) -> None:
    """What is asked for, how the file is called, what is inside."""
    xlsx = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    docx = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    orders: list[tuple[dict[str, Any], str, str]] = [
        (DAILY, "Kunlik xulosa 07.12.2026.pdf", "application/pdf"),
        (WEEKLY, "Haftalik hisobot 07.12.2026-13.12.2026.xlsx", xlsx),
        (
            {"kind": "monthly_xlsx", "from": "2026-12-01", "to": "2026-12-31"},
            "Oylik hisobot 01.12.2026-15.12.2026.xlsx",
            xlsx,
        ),
        ({"kind": "leads_xlsx", **WEEK}, "Lidlar 07.12.2026-13.12.2026.xlsx", xlsx),
        ({"kind": "matching_xlsx", **WEEK}, "Vaucher solishtirish 07.12.2026-13.12.2026.xlsx", xlsx),
        (
            {"kind": "tabel_docx", "year": 2026, "month": 12},
            "Davomat tabeli 2026-yil dekabr, barcha tumanlar.docx",
            docx,
        ),
    ]
    contents = {}
    for order, name, media_type in orders:
        report = rahbar.make(order)
        assert (report["kind"], report["file_name"]) == (order["kind"], name)
        assert report["params"] == {key: value for key, value in order.items() if key != "kind"}
        assert report["created_by"] == {"id": rahbar.user.id, "full_name": "Sinov Rahbar"}
        response = rahbar.download(report)
        assert response.status_code == 200
        assert response.headers["content-type"] == media_type
        plain, utf8 = f'filename="{name}"', f"filename*=UTF-8''{name.replace(' ', '%20')}"
        assert response.headers["content-disposition"] == f"attachment; {plain}; {utf8}".replace(
            "%20dekabr,", "%20dekabr%2C"
        )
        assert response.headers["cache-control"] == "no-store"
        assert len(response.content) == report["file_size"]
        contents[order["kind"]] = BytesIO(response.content)
    assert "2026-yil 7-dekabr" in PdfReader(contents["daily_pdf"]).pages[0].extract_text()
    assert load_workbook(contents["weekly_xlsx"])["Xulosa"]["A1"].value == "Haftalik hisobot"
    assert load_workbook(contents["monthly_xlsx"])["Xulosa"]["A1"].value == "Oylik hisobot"
    assert load_workbook(contents["leads_xlsx"]).worksheets[0]["C2"].value == "Sodiqov Bek"
    assert load_workbook(contents["matching_xlsx"]).worksheets[0]["A2"].value == "Sodiqov Bek"
    assert [row.cells[1].text for row in Document(contents["tabel_docx"]).tables[0].rows][2:-1] == [
        *("Aliyeva Aziza", "Azimov Botir", "Boboyev Bek", "Choriyev Davron")
    ]


@pytest.mark.parametrize(
    ("order", "name", "period"),
    [
        # The day and the week that have just begun: today itself is not in the future.
        ({"kind": "daily_pdf", "day": "2026-12-15"}, "Kunlik xulosa 15.12.2026.pdf", ("2026-12-15",) * 2),
        (
            {"kind": "weekly_xlsx", "from": "2026-12-15", "to": "2026-12-21"},
            "Haftalik hisobot 15.12.2026-15.12.2026.xlsx",
            ("2026-12-15",) * 2,
        ),
        # A week that is not over ends today: no zeros for days to come.
        (
            {"kind": "weekly_xlsx", "from": "2026-12-14", "to": "2026-12-20"},
            "Haftalik hisobot 14.12.2026-15.12.2026.xlsx",
            ("2026-12-14", "2026-12-15"),
        ),
        (
            {**WEEKLY, "source_id": [1]},
            "Haftalik hisobot 07.12.2026-13.12.2026, filtr bilan.xlsx",
            ("2026-12-07", "2026-12-13"),
        ),
        (
            {"kind": "leads_xlsx", **WEEK, "neglected": True, "course_id": [0]},
            "Qarovsiz lidlar 07.12.2026-13.12.2026, filtr bilan.xlsx",
            ("2026-12-07", "2026-12-13"),
        ),
        (
            {"kind": "matching_xlsx", **WEEK, "result": "found"},
            "Vaucher solishtirish 07.12.2026-13.12.2026, filtr bilan.xlsx",
            ("2026-12-07", "2026-12-13"),
        ),
        (
            {"kind": "tabel_docx", "year": 2026, "month": 12, "district_id": [0]},
            "Davomat tabeli 2026-yil dekabr, tumani tanilmaganlar.docx",
            ("2026-12-01", "2026-12-31"),
        ),
        (
            {"kind": "tabel_docx", "year": 2026, "month": 12, "district_id": [0, 1]},
            "Davomat tabeli 2026-yil dekabr, 2 ta tuman.docx",
            ("2026-12-01", "2026-12-31"),
        ),
    ],
)
def test_names_and_periods(
    rahbar: Reports, world: World, order: dict[str, Any], name: str, period: tuple[str, str]
) -> None:
    report = rahbar.make(order)
    assert report["file_name"] == name
    assert (report["first_day"], report["last_day"]) == period


@pytest.mark.parametrize(
    ("now", "everybody", "yunusobod"),
    [
        (date(2026, 12, 15), "2026-yil 14-dekabr holatiga ko'ra", "2026-yil 10-dekabr holatiga ko'ra"),
        (date(2026, 12, 31), "2026-yil 14-dekabr holatiga ko'ra", "2026-yil 10-dekabr holatiga ko'ra"),
        (date(2027, 1, 1), None, None),
    ],
)
def test_an_attendance_sheet_of_the_present_month_says_so(
    rahbar: Reports,
    db: Session,
    world: World,
    monkeypatch: pytest.MonkeyPatch,
    now: date,
    everybody: str | None,
    yunusobod: str | None,
) -> None:
    """Like the page: up to the last day of the sheet itself on which anybody has hours, 0 included."""
    monkeypatch.setattr(documents, "local_today", lambda: now)
    for citizen in db.scalars(select(VoucherCitizen)):
        citizen.district_id = world.yunusobod
    group = make_group(db, "SMM-02", course_id=world.smm, held_hours=4)
    absent = make_citizen(db, "Fozilov Farhod", district_id=world.chilonzor, group_id=group.id)
    make_attendance(db, absent, date(2026, 12, 14), "0")
    db.commit()

    def as_of(**districts: Any) -> str | None:
        report = rahbar.make({"kind": "tabel_docx", "year": 2026, "month": 12, **districts})
        lines = [p.text for p in Document(BytesIO(rahbar.download(report).content)).paragraphs]
        return next((line for line in lines if "holati" in line), None)

    assert (as_of(), as_of(district_id=[world.yunusobod])) == (everybody, yunusobod)


def test_a_name_from_the_dictionary_is_cleaned(rahbar: Reports, db: Session, world: World) -> None:
    district = db.get_one(District, world.yunusobod)
    district.name, district.region = '../../Юнусобод "tumani"/x', "Toshkent shahri"
    for citizen in db.scalars(select(VoucherCitizen)):
        citizen.district_id = district.id
    db.commit()
    report = rahbar.make({"kind": "tabel_docx", "year": 2026, "month": 12, "district_id": [district.id]})
    assert report["file_name"] == "Davomat tabeli 2026-yil dekabr, Юнусобод tumanix (Toshkent shahri).docx"
    header = rahbar.download(report).headers["content-disposition"]
    assert 'filename="Davomat tabeli 2026-yil dekabr, tumanix (Toshkent shahri).docx"' in header
    assert "%D0%AE%D0%BD%D1%83%D1%81%D0%BE%D0%B1%D0%BE%D0%B4" in header


@pytest.mark.parametrize(
    ("order", "error"),
    [
        ({**DAILY, "day": "2026-12-16"}, (422, "period_in_future", {})),
        ({**WEEKLY, "from": "2026-12-16", "to": "2026-12-20"}, (422, "period_in_future", {})),
        ({**WEEKLY, "from": "2026-12-01"}, (422, "period_too_long", {"max_days": 7})),
        (
            {**WEEKLY, "kind": "monthly_xlsx", "from": "2026-11-01"},
            (422, "period_too_long", {"max_days": 31}),
        ),
        ({**WEEKLY, "from": "2026-12-14"}, (422, "period_reversed", {})),
        ({"kind": "tabel_docx", "year": 2026, "month": 11}, (422, "report_empty", {})),
        ({"kind": "leads_xlsx", **WEEK, "q": "hech kim"}, (422, "report_empty", {})),
        ({"kind": "matching_xlsx", **WEEK, "q": "hech kim"}, (422, "report_empty", {})),
    ],
)
def test_refusals(
    rahbar: Reports, world: World, files: Path, order: dict[str, Any], error: tuple[int, str, dict[str, Any]]
) -> None:
    assert error_of(rahbar.post(order)) == error
    assert rahbar.list()["total"] == 0
    assert not list(files.glob("*"))


@pytest.mark.parametrize(
    "order",
    [
        {},
        {"kind": "yearly_xlsx"},
        {"kind": "daily_pdf"},
        {"kind": "weekly_xlsx"},  # a week has to be named
        {**WEEKLY, "courses": [1]},  # a misspelt filter
        {**DAILY, "course_id": [1]},
        {"kind": "leads_xlsx", **WEEK, "neglect": True},
        {"kind": "leads_xlsx", **WEEK, "status": ["yangi"]},
        {"kind": "tabel_docx", "year": 2026, "month": 13},
    ],
)
def test_wrong_orders(rahbar: Reports, order: dict[str, Any]) -> None:
    assert rahbar.post(order).status_code == 422


def test_empty_database(rahbar: Reports) -> None:
    """Reports about nothing show dashes; a list without anybody is refused."""
    assert (
        "ma'lumot hali yuklanmagan"
        in PdfReader(BytesIO(rahbar.download(rahbar.make(DAILY)).content)).pages[0].extract_text()
    )
    assert rahbar.make(WEEKLY)["file_size"] > 5000
    assert error_of(rahbar.post({"kind": "matching_xlsx", **WEEK}))[1] == "report_empty"


# ---------------------------------------------------------------------------------------------- the history
def test_history(rahbar: Reports, admin: Reports, world: World) -> None:
    first, second, third = rahbar.make(DAILY), admin.make(WEEKLY), rahbar.make({**DAILY, "day": "2026-12-08"})
    page = rahbar.list()
    assert [item["id"] for item in page["items"]] == [third["id"], second["id"], first["id"]]
    assert page["items"][1] == second
    assert [item["created_by"]["full_name"] for item in page["items"]] == [
        *("Sinov Rahbar", "Sinov Admin", "Sinov Rahbar")
    ]
    assert (page["total"], page["page"], page["page_size"]) == (3, 1, 50)
    only = rahbar.list(kind="daily_pdf", page_size=1, page=2)
    assert ([item["id"] for item in only["items"]], only["total"]) == ([first["id"]], 2)


@pytest.mark.parametrize("kind", ["leads_xlsx", "matching_xlsx"])
def test_audit(rahbar: Reports, admin: Reports, db: Session, world: World, kind: str) -> None:
    order = {**WEEK, "q": "00 000 00 01"}
    report = rahbar.make({"kind": kind, **order})
    rahbar.download(report)
    admin.delete(report)
    number, about = str(report["id"]), {"kind": kind, "file_name": report["file_name"]}
    assert trail(db) == [
        ("report_created", number, {"order": {**WEEK, "q": "***"}, **about}),  # a phone number is masked
        ("report_downloaded", number, about),
        ("report_deleted", number, about),
    ]
    users = db.scalars(select(AuditLog.user_id).order_by(AuditLog.id)).all()
    assert users == [rahbar.user.id, rahbar.user.id, admin.user.id]


# --------------------------------------------------------------------------------------------------- files
def test_files_are_private(rahbar: Reports, world: World, files: Path) -> None:
    rahbar.make(DAILY)
    (stored,) = files.iterdir()
    assert storage._STORED_NAME.fullmatch(stored.name)  # tells nothing about the content
    assert (stored.stat().st_mode & 0o777, files.stat().st_mode & 0o777) == (0o600, 0o700)


def test_delete(rahbar: Reports, admin: Reports, world: World, files: Path) -> None:
    report = rahbar.make(DAILY)
    assert rahbar.delete(report).status_code == 403  # only who manages the settings
    assert admin.delete(report).status_code == 204
    assert not list(files.iterdir())
    assert error_of(rahbar.download(report)) == (404, "report_not_found", {})
    assert error_of(admin.delete(report)) == (404, "report_not_found", {})


def test_lost_file(rahbar: Reports, admin: Reports, world: World, files: Path) -> None:
    """For instance after a restored backup: the row is there, the file is not."""
    report = rahbar.make(DAILY)
    for stored in files.iterdir():
        stored.unlink()
    assert error_of(rahbar.download(report)) == (404, "report_file_missing", {})
    assert admin.delete(report).status_code == 204


@pytest.mark.parametrize(
    "stored_name", ["../secret.txt", "/etc/passwd", "secret.txt", "", "a" * 31, f"{'a' * 32}/../secret.txt"]
)
def test_a_changed_row_opens_no_other_file(
    rahbar: Reports, admin: Reports, db: Session, data_dir: Path, files: Path, stored_name: str
) -> None:
    files.mkdir()
    (files / ("a" * 32)).mkdir()
    for folder in (data_dir, files):
        (folder / "secret.txt").write_text("sir")
    row = ReportFile(kind=ReportKind.DAILY_PDF, file_name="x.pdf", stored_name=stored_name)
    db.add(row)
    db.commit()
    assert error_of(rahbar.download({"id": row.id})) == (404, "report_file_missing", {})
    assert admin.delete({"id": row.id}).status_code == 204  # the row goes, the files stay
    assert (data_dir / "secret.txt").exists()
    assert (files / "secret.txt").exists()


def test_a_failure_leaves_no_file(
    rahbar: Reports, world: World, files: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_summary: object, stream: BytesIO) -> None:
        stream.write(b"%PDF")
        raise OSError("disk full")

    monkeypatch.setattr(documents, "write_daily_summary", fail)
    with pytest.raises(OSError, match="disk full"):
        rahbar.post(DAILY)
    assert not list(files.iterdir())
    assert rahbar.list()["total"] == 0


def test_leftovers_are_removed(rahbar: Reports, world: World, files: Path) -> None:
    """Files that never got a row: old ones go when the next document is made."""
    kept = rahbar.make(DAILY)
    old, fresh, foreign = files / ("a" * 32), files / ("b" * 32), files / f"{'c' * 32}.txt"
    two_days_ago = time.time() - 2 * 24 * 3600
    for path in (old, fresh, foreign):
        path.write_text("x")
    for path in files.iterdir():
        if path != fresh:
            os.utime(path, (two_days_ago, two_days_ago))
    rahbar.make(WEEKLY)
    assert not old.exists()
    assert fresh.exists()
    assert foreign.exists()
    assert rahbar.download(kept).status_code == 200


@pytest.fixture
def temporary(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A folder for temporary files that belongs to this test alone."""
    folder = tmp_path_factory.mktemp("tmp")
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


def test_sheets_of_a_failed_workbook_are_removed(rahbar: Reports, world: World, temporary: Path) -> None:
    """openpyxl leaves them, with names and phone numbers. Nothing else in that folder may be touched."""
    outside = temporary.parent / "outside.txt"
    outside.write_text("x")
    old, fresh = Path(create_temporary_file()), Path(create_temporary_file())  # the names it gives them today
    foreign = [
        temporary / name for name in ("openpyxl.notes.txt", "openpyxl.AB_12xyz", "my.openpyxl.ab_12xyz")
    ]
    for path in (old, fresh, *foreign):
        path.write_text("x")
    folder, link = temporary / "openpyxl.folder_1", temporary / "openpyxl.symlink1"
    folder.mkdir()
    link.symlink_to(outside)
    two_days_ago = time.time() - 2 * 24 * 3600
    for path in (old, *foreign, folder, outside):
        os.utime(path, (two_days_ago, two_days_ago))
    os.utime(link, (two_days_ago, two_days_ago), follow_symlinks=False)
    rahbar.make(DAILY)
    assert set(temporary.iterdir()) == {fresh, *foreign, folder, link}
    assert outside.exists()


def test_sheets_of_other_users_stay(
    rahbar: Reports, world: World, temporary: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sheet = temporary / "openpyxl.ab_12xyz"
    sheet.write_text("x")
    os.utime(sheet, (0, 0))
    monkeypatch.setattr(os, "geteuid", lambda: sheet.stat().st_uid + 1)
    rahbar.make(DAILY)
    assert sheet.exists()


# --------------------------------------------------------------------------------------------- permissions
@pytest.mark.parametrize(("kind", "column"), [("leads_xlsx", "D"), ("matching_xlsx", "B")])
def test_phone_numbers_follow_the_permission(
    rahbar: Reports, admin: Reports, world: World, monkeypatch: pytest.MonkeyPatch, kind: str, column: str
) -> None:
    """Who may export but not see phone numbers gets masked ones, and no older file with full ones."""
    allowed = permissions.ROLE_PERMISSIONS[Role.RAHBAR] - {Permission.PHONES_VIEW}
    monkeypatch.setitem(permissions.ROLE_PERMISSIONS, Role.RAHBAR, allowed)
    order = {"kind": kind, **WEEK, "q": "nodira"}

    def phones(content: bytes) -> list[Any]:
        return [cell.value for cell in load_workbook(BytesIO(content)).worksheets[0][column][1:]]

    masked, full = rahbar.make(order), admin.make(order)
    assert "nodira" not in full["file_name"].lower()  # nor does the name of the file tell who was looked for
    assert phones(rahbar.download(masked).content) == ["+998 00 *** ** 05"]
    assert phones(admin.download(full).content) == ["+998 00 000 00 05"]
    assert error_of(rahbar.download(full)) == (403, "forbidden", {})
    assert phones(admin.download(masked).content) == ["+998 00 *** ** 05"]
    assert masked["params"] == full["params"] == {**WEEK, "q": "nodira"}


def test_export_alone_is_not_enough(rahbar: Reports, monkeypatch: pytest.MonkeyPatch) -> None:
    """A document covers all operators, so it is not for somebody who may only see his own leads."""
    monkeypatch.setitem(
        permissions.ROLE_PERMISSIONS, Role.RAHBAR, frozenset({Permission.EXPORT, Permission.OWN_VIEW})
    )
    assert error_of(rahbar.post(DAILY)) == (403, "forbidden", {})
