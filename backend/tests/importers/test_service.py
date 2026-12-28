"""Life cycle of an import: storing the upload, deciding what comes next, the job, cleaning up."""

from __future__ import annotations

import io
import json
import os
import threading
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.errors import ApiError
from app.core.clock import utc_now
from app.core.config import get_settings
from app.models import AuditLog, ImportBatch, ImportMapping, SheetEnrollment
from app.models.enums import ImportKind, ImportStatus
from app.services import pipeline
from app.services.app_settings import FreshnessSettings
from app.services.importers import freshness, registry, service
from app.services.importers.base import ImportContext, ImportFailed
from app.services.importers.detect import detect
from app.services.importers.freshness import source_freshness
from app.services.importers.mapping import FieldSpec, TabularImporter, open_mapped, value_code
from tests.factories import make_user, tashkent
from tests.importers.conftest import Imports
from tests.importers.helpers import HEADER, PEOPLE, csv_file, save, workbook, xlsx

SHEET = xlsx(HEADER, *PEOPLE)
STATUSES = {"tugatgan": (r"^oqishni tugatgan",), "ariza": (r"ariza",), "boshqa": ()}


class CitizenImporter(TabularImporter):
    """Reads a table with a status column and remembers what it was given."""

    kind = ImportKind.VOUCHER
    fields = (
        FieldSpec("name", (r"f i sh",), required=True),
        FieldSpec("status", (r"holat",), kind="status", codes=STATUSES),
    )
    marker: tuple[str, ...] = (r"vaucher", r"holat")

    def __init__(self) -> None:
        self.seen: list[tuple[str, str | None]] = []

    def run(self, ctx: ImportContext) -> None:
        with open_mapped(ctx, self.fields) as source:
            for table in source.tables:
                for record in table.records():
                    self.seen.append(
                        (record.text("name"), value_code(ctx.mapping, "status", record.get("status")))
                    )
                    ctx.report.new += 1


@pytest.fixture
def citizens(monkeypatch: pytest.MonkeyPatch) -> CitizenImporter:
    importer = CitizenImporter()
    monkeypatch.setitem(registry.IMPORTERS, ImportKind.VOUCHER, importer)
    return importer


def citizens_file(*rows: tuple[str, str | None], status_title: str = "Holati") -> bytes:
    return xlsx(
        ("Vaucherlar",), ("T/r", "F.I.Sh.", status_title), *((i, *row) for i, row in enumerate(rows, 1))
    )


@pytest.fixture
def actions(db: Session) -> Any:
    """Actions written to the audit trail so far."""
    return lambda: list(db.scalars(select(AuditLog.action).order_by(AuditLog.id)))


def enrolled(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(SheetEnrollment)) or 0


# --- From the upload to the result ------------------------------------------------------------------------


def test_first_upload_asks_for_the_columns_and_then_runs(imports: Imports, db: Session, actions: Any) -> None:
    user = make_user(db)
    db.commit()
    upload = imports.upload(SHEET, "Kursga yozilganlar.xlsx", user=user)
    batch = upload.batch
    assert not upload.is_duplicate
    assert (batch.kind, batch.status) == (ImportKind.SHEET, ImportStatus.NEEDS_MAPPING)
    assert (batch.file_name, batch.file_size) == ("Kursga yozilganlar.xlsx", len(SHEET))
    assert batch.uploaded_by_id == user.id
    assert [path.read_bytes() for path in imports.files()] == [SHEET]

    assert imports.agree(batch).status == ImportStatus.RUNNING

    done = imports.run(batch)
    assert done.status == ImportStatus.DONE
    assert (done.rows_total, done.rows_new, done.rows_skipped, done.rows_error) == (3, 3, 0, 0)
    assert done.started_at
    assert done.finished_at
    assert done.started_at <= done.finished_at
    assert done.summary["sheets"] == ["Varaq"]
    assert (done.stored_name, imports.files()) == (None, [])  # the file holds personal data
    assert enrolled(db) == 3
    assert actions() == ["import_uploaded", "import_mapped", "import_done"]


def test_same_columns_need_no_wizard_the_second_time(imports: Imports, db: Session) -> None:
    imports.load(SHEET, options={"full_snapshot": False})
    header = [HEADER[i] for i in (4, 1, 3, 2, 0)]
    person = ("izoh", "Rahimov Bek", "Massaj", "00 444 44 44", 1)
    batch = imports.upload(csv_file(header, person, delimiter=";"), "boshqa.csv").batch
    assert batch.status == ImportStatus.RUNNING
    assert batch.options == {"full_snapshot": False}  # the answers to the questions are remembered too
    assert imports.run(batch).rows_new == 1
    assert enrolled(db) == 4


def test_new_column_opens_the_wizard_with_the_earlier_answers(imports: Imports, db: Session) -> None:
    """The owner once chose "Izoh" for the course; the program would have suggested another column."""
    imports.load(SHEET, columns={"name": "f i sh", "course": "vaucher boyicha izoh"})
    batch = imports.upload(xlsx((*HEADER, "Sana"), *PEOPLE)).batch
    assert batch.status == ImportStatus.NEEDS_MAPPING
    preview = service.preview(db, batch.id)
    assert {field.name: field.suggested for field in preview.fields} == {
        "name": "f i sh",
        "phone": "telefon raqami",
        "course": "vaucher boyicha izoh",
        "note": None,
    }
    assert not preview.saved_mapping


def test_preview_describes_the_file(imports: Imports, db: Session) -> None:
    preview = service.preview(db, imports.upload(SHEET).batch.id)
    assert preview.kind == ImportKind.SHEET
    assert [header.model_dump() for header in preview.headers[1:3]] == [
        {"key": "f i sh", "title": "F.I.Sh.", "samples": [row[1] for row in PEOPLE]},
        {
            "key": "telefon raqami",
            "title": "Telefon raqami",
            "samples": ["+998 00 111-11-11", "00 222 22 22", "998003333333"],
        },
    ]
    assert [field.model_dump() for field in preview.fields[:2]] == [
        {"name": "name", "required": True, "kind": "text", "shared": False, "suggested": "f i sh"},
        {"name": "phone", "required": False, "kind": "phone", "shared": False, "suggested": "telefon raqami"},
    ]
    assert (preview.value_fields, preview.options) == ([], {"full_snapshot": True})


# --- The same file again ----------------------------------------------------------------------------------


def test_file_that_was_imported_before_is_not_imported_again(imports: Imports, db: Session) -> None:
    first = imports.load(SHEET)
    again = imports.upload(SHEET, "nusxa.xlsx")
    assert (again.batch.id, again.is_duplicate) == (first.id, True)
    assert imports.upload(SHEET, kind=ImportKind.SHEET).is_duplicate
    assert imports.files() == []
    assert db.scalar(select(func.count()).select_from(ImportBatch)) == 1


def test_forced_import_repeats_the_work_without_doubling_rows(imports: Imports, db: Session) -> None:
    imports.load(SHEET)
    upload = imports.upload(SHEET, force=True)
    assert not upload.is_duplicate
    done = imports.run(upload.batch)
    assert (done.rows_new, done.rows_updated, done.rows_skipped) == (0, 0, 3)
    assert enrolled(db) == 3


def test_wrong_answer_can_be_corrected(imports: Imports, db: Session) -> None:
    """`remap` asks for the columns again although they are known, starting from the answer given before."""
    imports.load(SHEET, columns={"name": "tanlagan kursi"})
    batch = imports.upload(SHEET, remap=True).batch
    assert batch.status == ImportStatus.NEEDS_MAPPING
    preview = service.preview(db, batch.id)
    db.rollback()
    assert preview.saved_mapping
    assert preview.suggested_answer().columns == {"name": "tanlagan kursi"}
    imports.run(imports.agree(batch, columns={"name": "f i sh"}))
    active = select(SheetEnrollment.raw_name).where(SheetEnrollment.is_active).order_by(SheetEnrollment.id)
    assert list(db.scalars(active)) == [row[1] for row in PEOPLE]


def test_wish_to_choose_the_columns_again_survives_the_question_about_the_kind(
    imports: Imports, db: Session
) -> None:
    """The columns of the unknown file are remembered, but the user has come back because they are wrong."""
    unknown = xlsx(("Kim", "Gap"), ("Aliyev Vali", "Umarov Said"))
    assert imports.upload(unknown).batch.kind is None
    for columns in ({"name": "gap"}, {"name": "kim"}):
        batch = service.choose_kind(db, imports.upload(unknown, remap=True).batch.id, ImportKind.SHEET)
        db.commit()
        assert batch.status == ImportStatus.NEEDS_MAPPING
        assert imports.run(imports.agree(batch, columns=columns)).status == ImportStatus.DONE
    again = service.choose_kind(db, imports.upload(unknown, force=True).batch.id, ImportKind.SHEET)
    db.commit()
    assert again.status == ImportStatus.RUNNING


def test_answer_with_which_no_row_could_be_read_is_asked_for_again(imports: Imports, db: Session) -> None:
    """Otherwise every later file with these columns would fail as well, and without a wizard."""
    file = xlsx((*HEADER, "Bo'sh", "Yana"), *((*row, "-", "-") for row in PEOPLE))
    failed = imports.run(imports.agree(imports.upload(file).batch, columns={"name": "bosh", "phone": "yana"}))
    assert (failed.status, failed.summary["code"]) == (ImportStatus.FAILED, "all_rows_failed")
    batch = imports.upload(file).batch
    assert batch.status == ImportStatus.NEEDS_MAPPING
    assert imports.run(imports.agree(batch, columns={"name": "f i sh"})).status == ImportStatus.DONE
    assert imports.upload(file, force=True).batch.status == ImportStatus.RUNNING


def people(count: int) -> bytes:
    names = (f"Karimov Sinov{chr(97 + i // 26)}{chr(97 + i % 26)}" for i in range(count))
    return xlsx(HEADER, *((i, name, f"00 333 33 {i:02}", "Massaj") for i, name in enumerate(names)))


def active(db: Session) -> int:
    db.rollback()
    return db.scalar(select(func.count()).where(SheetEnrollment.is_active)) or 0


def test_a_part_of_the_list_does_not_retire_the_others(imports: Imports, db: Session, actions: Any) -> None:
    """The first file was the full list. The next one has the same columns but only some of the people."""
    imports.load(people(200))
    imports.run(imports.upload(people(160)).batch)
    assert active(db) == 160  # 40 of 200 are not more than a fifth
    imports.load(people(200))

    batch = imports.run(imports.upload(people(159)).batch)
    assert (batch.status, batch.started_at) == (ImportStatus.NEEDS_MAPPING, None)
    assert batch.summary == {"code": "looks_partial", "params": {"missing": 41, "stored": 200}}
    assert active(db) == 200
    assert len(imports.files()) == 1
    assert service.preview(db, batch.id).options == {"full_snapshot": False}

    done = imports.run(imports.agree(batch))
    assert (done.status, done.rows_skipped, done.summary["left_out"]) == (ImportStatus.DONE, 159, 0)
    assert active(db) == 200
    assert imports.files() == []


def test_a_shorter_list_can_be_the_full_one(imports: Imports, db: Session) -> None:
    imports.load(people(100))
    batch = imports.run(imports.upload(people(30)).batch)
    assert batch.summary["params"] == {"missing": 70, "stored": 100}
    done = imports.run(imports.agree(batch, options={"full_snapshot": True}))
    assert (done.status, done.summary["left_out"]) == (ImportStatus.DONE, 70)
    assert active(db) == 30


def test_the_answer_counts_only_for_the_columns_it_was_asked_about(imports: Imports, db: Session) -> None:
    """With the courses taken for names all 30 people would go, and nobody was told that."""
    imports.load(people(30))
    batch = imports.run(imports.upload(people(10)).batch)
    assert batch.summary["params"] == {"missing": 20, "stored": 30}
    columns, full = {"name": "tanlagan kursi", "phone": "telefon raqami"}, {"full_snapshot": True}
    batch = imports.run(imports.agree(batch, columns=columns, options=full))
    assert batch.summary == {"code": "looks_partial", "params": {"missing": 30, "stored": 30}}
    assert active(db) == 30
    done = imports.run(imports.agree(batch, columns=columns, options=full))
    assert (done.status, done.summary["left_out"]) == (ImportStatus.DONE, 30)


def test_small_lists_shrink_without_a_question(imports: Imports, db: Session) -> None:
    imports.load(people(10))
    assert imports.run(imports.upload(people(5)).batch).status == ImportStatus.DONE  # 5 people
    assert active(db) == 5


@pytest.mark.parametrize("remap", [False, True], ids=["known columns", "through the wizard"])
def test_another_part_of_a_small_list_raises_the_question(imports: Imports, db: Session, remap: bool) -> None:
    """The wizard asks whether the list is complete, but only now it is known that everybody would go."""
    imports.load(people(15))
    others = xlsx(
        HEADER, *((n, f"Aliyev {chr(65 + n) * 3}", f"00 555 00 {n:02d}", "Massaj", "") for n in range(15))
    )
    batch = imports.upload(others, remap=remap).batch
    batch = imports.run(imports.agree(batch) if remap else batch)
    assert (batch.status, batch.summary["code"]) == (ImportStatus.NEEDS_MAPPING, "looks_partial")
    assert active(db) == 15


def test_failed_import_does_not_count_as_imported(imports: Imports) -> None:
    batch = imports.upload(SHEET).batch
    imports.agree(batch)
    for path in imports.files():
        path.unlink()
    assert imports.run(batch).summary == {"code": "file_missing", "params": {}}
    assert not imports.upload(SHEET).is_duplicate


# --- Which kind of file -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("content", "kind"),
    [
        pytest.param(SHEET, ImportKind.SHEET, id="sheet"),
        pytest.param(csv_file(HEADER, *PEOPLE, encoding="cp1251"), ImportKind.SHEET, id="sheet as CSV"),
        pytest.param(
            json.dumps({"name": "Lidlar", "type": "private_channel", "messages": []}).encode(),
            ImportKind.TELEGRAM,
            id="telegram",
        ),
        pytest.param(b'\xef\xbb\xbf {"messages" : [ {}]}', ImportKind.TELEGRAM, id="telegram with a mark"),
        pytest.param(b'{"chats": {}}', None, id="other JSON"),
        pytest.param(xlsx(("F.I.Sh.", "Yoshi"), ("Aliyev Vali", 20)), None, id="nothing tell-tale"),
        pytest.param(xlsx(("Izoh", "Yoshi"), ("salom", 20)), None, id="no person"),
    ],
)
def test_kind_is_guessed_from_the_content(tmp_path: Path, content: bytes, kind: ImportKind | None) -> None:
    assert detect(save(tmp_path, content)) == kind


def test_best_fitting_kind_wins_and_a_tie_is_not_guessed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, citizens: CitizenImporter
) -> None:
    monkeypatch.setattr(registry, "IMPORTERS", {ImportKind.VOUCHER: citizens})
    people = citizens_file(("Aliyev Vali", "Ariza"))
    assert detect(save(tmp_path, people)) == ImportKind.VOUCHER

    class Twin(CitizenImporter):
        kind = ImportKind.ATTENDANCE

    monkeypatch.setattr(registry, "IMPORTERS", {ImportKind.VOUCHER: citizens, ImportKind.ATTENDANCE: Twin()})
    assert detect(save(tmp_path, people)) is None

    class Poorer(CitizenImporter):
        kind = ImportKind.ATTENDANCE
        marker = (r"holat",)

    monkeypatch.setattr(
        registry, "IMPORTERS", {ImportKind.VOUCHER: citizens, ImportKind.ATTENDANCE: Poorer()}
    )
    assert detect(save(tmp_path, people)) == ImportKind.VOUCHER


def test_user_names_the_kind_of_an_unrecognised_file(imports: Imports, db: Session, actions: Any) -> None:
    batch = imports.upload(xlsx(("Ism", "Yoshi"), ("Aliyev Vali", 20))).batch
    assert (batch.kind, batch.status) == (None, ImportStatus.UPLOADED)
    with pytest.raises(ApiError) as caught:
        service.preview(db, batch.id)
    assert (caught.value.status, caught.value.code) == (409, "import_not_waiting")
    db.rollback()

    chosen = service.choose_kind(db, batch.id, ImportKind.SHEET)
    db.commit()
    assert (chosen.kind, chosen.status) == (ImportKind.SHEET, ImportStatus.NEEDS_MAPPING)
    assert imports.run(imports.agree(batch)).rows_new == 1
    assert actions() == ["import_uploaded", "import_kind_chosen", "import_mapped", "import_done"]


def test_wrongly_guessed_kind_can_be_changed(
    imports: Imports, db: Session, citizens: CitizenImporter
) -> None:
    batch = imports.upload(SHEET).batch
    changed = service.choose_kind(db, batch.id, ImportKind.VOUCHER)
    db.commit()
    assert (changed.kind, changed.status) == (ImportKind.VOUCHER, ImportStatus.NEEDS_MAPPING)


def test_kind_without_an_importer_is_reported(imports: Imports, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(registry.IMPORTERS, ImportKind.ADS, raising=False)
    batch = imports.upload(SHEET, kind=ImportKind.ADS).batch
    assert batch.status == ImportStatus.FAILED
    assert batch.summary == {"code": "kind_not_supported", "params": {"kind": "ads"}}


def test_kind_without_columns_runs_at_once(imports: Imports, monkeypatch: pytest.MonkeyPatch) -> None:
    class PostsImporter:
        kind = ImportKind.TELEGRAM

        def run(self, ctx: ImportContext) -> None:
            assert ctx.mapping is None
            ctx.report.new = len(json.loads(ctx.path.read_bytes())["messages"])

    monkeypatch.setitem(registry.IMPORTERS, ImportKind.TELEGRAM, PostsImporter())
    batch = imports.upload(b'{"messages": [1, 2]}').batch
    assert batch.status == ImportStatus.RUNNING
    assert imports.run(batch).rows_new == 2


# --- Free-text statuses -----------------------------------------------------------------------------------


def test_statuses_are_matched_once_and_remembered(
    imports: Imports, db: Session, citizens: CitizenImporter
) -> None:
    rows = (("Aliyev Vali", "Ўқишни тугатган"), ("Umarov Said", "ўқишни тугатган"), ("Umarov Ali", "Ketgan"))
    batch = imports.upload(citizens_file(*rows)).batch
    [field] = service.preview(db, batch.id).value_fields
    db.rollback()
    assert (field.field, field.header, field.codes) == ("status", "holati", ["tugatgan", "ariza", "boshqa"])
    assert [value.model_dump() for value in field.values] == [
        {"raw": "Ўқишни тугатган", "count": 2, "suggested": "tugatgan", "is_new": True},
        {"raw": "Ketgan", "count": 1, "suggested": None, "is_new": True},
    ]
    answers = {"Ўқишни тугатган": "tugatgan", "Ketgan": "boshqa"}
    imports.run(imports.agree(batch, values={"status": answers}))
    assert [code for _name, code in citizens.seen] == ["tugatgan", "tugatgan", "boshqa"]

    known = imports.upload(citizens_file(("Rahimov Bek", "KETGAN"))).batch
    assert known.status == ImportStatus.RUNNING


def test_new_status_text_opens_the_wizard_again(
    imports: Imports, db: Session, citizens: CitizenImporter
) -> None:
    first = imports.upload(citizens_file(("Umarov Ali", "Ketgan"))).batch
    imports.run(imports.agree(first, values={"status": {"Ketgan": "boshqa"}}))

    batch = imports.upload(citizens_file(("Umarov Ali", "Ketgan"), ("Umarov Said", "Arizasi bor"))).batch
    assert batch.status == ImportStatus.NEEDS_MAPPING
    preview = service.preview(db, batch.id)
    assert preview.saved_mapping
    assert [value.model_dump() for value in preview.value_fields[0].values] == [
        {"raw": "Ketgan", "count": 1, "suggested": "boshqa", "is_new": False},
        {"raw": "Arizasi bor", "count": 1, "suggested": "ariza", "is_new": True},
    ]


def test_texts_of_the_status_column_the_user_picks(
    imports: Imports, db: Session, citizens: CitizenImporter
) -> None:
    content = xlsx(("F.I.Sh.", "Holat", "Holat"), ("Aliyev Vali", "1-bosqich", "Ariza topshirgan"))
    batch = imports.upload(content, kind=ImportKind.VOUCHER).batch
    [suggested] = service.preview(db, batch.id).value_fields
    [picked] = service.preview(db, batch.id, {"status": "holat#2", "nima": "x", "name": "yo'q"}).value_fields
    assert [value.raw for value in suggested.values] == ["1-bosqich"]
    assert [value.raw for value in picked.values] == ["Ariza topshirgan"]


def test_table_without_a_status_column(imports: Imports, db: Session, citizens: CitizenImporter) -> None:
    batch = imports.upload(xlsx(("Vaucherlar",), ("T/r", "F.I.Sh."), (1, "Aliyev Vali"))).batch
    assert service.preview(db, batch.id).value_fields == []


# --- Answers that are refused -----------------------------------------------------------------------------


def test_wrong_answer_leaves_the_batch_waiting(imports: Imports, db: Session) -> None:
    batch = imports.upload(SHEET).batch
    with pytest.raises(ApiError) as caught:
        imports.agree(batch, columns={"phone": "telefon raqami"})
    assert (caught.value.code, caught.value.params) == ("mapping_field_required", {"field": "name"})
    assert imports.stored(batch.id).status == ImportStatus.NEEDS_MAPPING
    assert db.scalar(select(func.count()).select_from(ImportMapping)) == 0


def test_second_answer_is_refused(imports: Imports, db: Session) -> None:
    batch = imports.upload(SHEET).batch
    answer = service.preview(db, batch.id).suggested_answer()
    db.rollback()
    imports.agree(batch)
    with pytest.raises(ApiError) as caught:
        service.submit_mapping(db, batch.id, answer)
    assert (caught.value.status, caught.value.code) == (409, "import_not_waiting")


def test_unknown_batch(db: Session) -> None:
    for call in (service.get_batch, service.preview):
        with pytest.raises(ApiError) as caught:
            call(db, 999)
        assert (caught.value.status, caught.value.code) == (404, "import_not_found")


def test_waiting_batch_whose_file_is_gone(imports: Imports, db: Session) -> None:
    batch = imports.upload(SHEET).batch
    answer = service.preview(db, batch.id).suggested_answer()
    db.rollback()
    [path] = imports.files()
    path.unlink()
    for call in (lambda: service.preview(db, batch.id), lambda: service.submit_mapping(db, batch.id, answer)):
        with pytest.raises(ApiError) as caught:
            call()
        assert (caught.value.status, caught.value.code) == (422, "file_missing")


# --- Files that cannot be used ----------------------------------------------------------------------------


def test_unreadable_file_fails_at_once(imports: Imports, actions: Any) -> None:
    batch = imports.upload(b"%PDF-1.7 \x00\x01", "hujjat.pdf").batch
    assert batch.status == ImportStatus.FAILED
    assert batch.summary == {"code": "file_not_table", "params": {}}
    assert batch.finished_at
    assert imports.files() == []
    assert actions() == ["import_uploaded", "import_failed"]


def test_file_without_a_header_fails_at_once(imports: Imports) -> None:
    assert imports.upload(xlsx(*PEOPLE)).batch.summary["code"] == "header_not_found"


def test_size_is_limited_while_the_file_is_received(
    imports: Imports, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    source = io.BytesIO(bytes(5 * 1024 * 1024))
    with pytest.raises(ApiError) as caught:
        service.create_batch(db, source, "katta.xlsx")
    assert (caught.value.status, caught.value.code) == (413, "file_too_large")
    assert caught.value.params == {"max_mb": 1}
    assert source.tell() == 2 * 1024 * 1024  # stopped at the first piece beyond the limit
    assert imports.files() == []
    assert db.scalar(select(func.count()).select_from(ImportBatch)) == 0


def test_empty_file_is_refused(imports: Imports) -> None:
    with pytest.raises(ApiError) as caught:
        imports.upload(b"")
    assert (caught.value.status, caught.value.code) == (422, "file_empty")
    assert imports.files() == []


def test_stored_file_is_private_and_has_a_random_name(imports: Imports) -> None:
    imports.upload(SHEET, "../../etc/passwd.xlsx")
    [path] = imports.files()
    assert service._STORED_NAME.fullmatch(path.name)
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        ("Avgust ro'yxati.xlsx", "Avgust ro'yxati.xlsx"),
        ("C:\\Hujjatlar\\ro'yxat.xlsx", "ro'yxat.xlsx"),
        ("../../etc/passwd", "passwd"),
        ("a\x00b\nc\t.csv", "abc.csv"),
        ("ro'yxat\u202excslx.exe", "ro'yxatxcslx.exe"),
        ("  a   b .xlsx", "a b .xlsx"),
        ("x" * 300 + ".xlsx", "x" * 150 + ".xlsx"),
        ("x" * 300, "x" * 150),
        ("nuqta. bu kengaytma emas balki gap", "nuqta. bu kengaytma emas balki gap"),
        (".", "fayl"),
        ("", "fayl"),
        (None, "fayl"),
    ],
)
def test_file_name_is_cleaned_for_display(raw: str | None, shown: str) -> None:
    assert service.display_name(raw) == shown


# --- The job ----------------------------------------------------------------------------------------------


def test_nothing_changes_when_every_row_is_wrong(imports: Imports, db: Session) -> None:
    """A wrong column was chosen for the name. Without this rule the whole list would be marked as gone."""
    imports.load(SHEET)
    rows = [("", None, None, "Massaj", "x")] * 2
    failed = imports.run(imports.upload(xlsx(HEADER, *rows), kind=ImportKind.SHEET).batch)
    assert (failed.status, failed.summary["code"]) == (ImportStatus.FAILED, "all_rows_failed")
    assert (failed.rows_total, failed.rows_error, failed.rows_new) == (2, 2, 0)
    assert [error["row"] for error in failed.errors] == [2, 3]
    assert db.scalar(select(func.count()).where(SheetEnrollment.is_active)) == 3


def test_table_without_rows(imports: Imports, db: Session) -> None:
    imports.load(SHEET)
    failed = imports.run(imports.upload(xlsx(HEADER)).batch)
    assert (failed.status, failed.summary["code"]) == (ImportStatus.FAILED, "no_rows")
    assert db.scalar(select(func.count()).where(SheetEnrollment.is_active)) == 3


def test_recalculation_belongs_to_the_import(
    imports: Imports, db: Session, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """When it fails, the new rows are taken back, and the log does not quote personal data."""
    batch = imports.agree(imports.upload(SHEET).batch)

    def fail(ctx: ImportContext) -> None:
        assert ctx.batch.kind == ImportKind.SHEET
        assert enrolled(ctx.db) == 3
        raise ValueError(ctx.db.scalar(select(SheetEnrollment.raw_name).limit(1)))

    monkeypatch.setattr(pipeline, "after_import", fail)
    failed = imports.run(batch)
    assert (failed.status, failed.summary) == (ImportStatus.FAILED, {"code": "internal", "params": {}})
    assert (failed.rows_new, enrolled(db), imports.files()) == (0, 0, [])
    assert f"Import {batch.id} failed with ValueError" in caplog.text
    assert "Karimova" not in caplog.text


def test_job_runs_only_accepted_batches(imports: Imports) -> None:
    batch = imports.upload(SHEET).batch
    assert imports.run(batch).status == ImportStatus.NEEDS_MAPPING
    imports.agree(batch)
    first = imports.run(batch)
    assert imports.run(batch).finished_at == first.finished_at
    service.run_batch(imports.session_factory, 999)


def test_imports_run_one_after_another(imports: Imports) -> None:
    batch = imports.agree(imports.upload(SHEET).batch)
    job = threading.Thread(target=service.run_batch, args=(imports.session_factory, batch.id))
    with service._one_at_a_time:
        job.start()
        job.join(timeout=0.2)
        assert job.is_alive()
        assert imports.stored(batch.id).started_at is None
    job.join(timeout=30)
    assert imports.stored(batch.id).status == ImportStatus.DONE


def test_files_can_be_kept(imports: Imports, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "keep_uploads", True)
    done = imports.load(SHEET)
    assert [path.name for path in imports.files()] == [done.stored_name]


# --- After a restart, and leftovers -----------------------------------------------------------------------


def test_restart_ends_batches_that_were_running(
    imports: Imports, session_factory: sessionmaker[Session], actions: Any
) -> None:
    running = imports.agree(imports.upload(SHEET).batch)
    waiting = imports.upload(xlsx(("Ism", "Izoh"), ("Aliyev Vali", "x"))).batch
    service.on_startup(session_factory)
    stopped = imports.stored(running.id)
    assert (stopped.status, stopped.summary["code"]) == (ImportStatus.FAILED, "interrupted")
    assert imports.stored(waiting.id).status == ImportStatus.NEEDS_MAPPING
    assert len(imports.files()) == 1
    assert actions()[-1] == "import_failed"


@pytest.fixture
def old_files(imports: Imports) -> Iterator[Path]:
    """A folder with files of several origins, all of them ten days old."""
    imports.uploads.mkdir()
    for name in ("a" * 32, "eslatma.txt"):
        (imports.uploads / name).write_bytes(b"x")
    yield imports.uploads
    assert (imports.uploads / "eslatma.txt").exists()  # not ours


def age(path: Path, days: int) -> None:
    moment = (utc_now() - timedelta(days=days)).timestamp()
    os.utime(path, (moment, moment))


def test_abandoned_uploads_are_deleted_after_a_week(imports: Imports, db: Session, old_files: Path) -> None:
    batch = imports.upload(SHEET).batch
    assert batch.stored_name
    for path in imports.files():
        age(path, days=10)
    service.remove_leftovers(db)
    assert {path.name for path in imports.files()} == {batch.stored_name, "eslatma.txt"}

    stored = service.get_batch(db, batch.id)
    stored.created_at = utc_now() - timedelta(days=8)
    db.commit()
    imports.upload(csv_file(("Ism", "Izoh"), ("Aliyev Vali", "x")))  # every upload cleans up first
    expired = imports.stored(batch.id)
    assert (expired.status, expired.summary["code"]) == (ImportStatus.FAILED, "expired")
    assert batch.stored_name not in {path.name for path in imports.files()}


# --- Freshness --------------------------------------------------------------------------------------------


def test_freshness_of_every_source(db: Session) -> None:
    now = utc_now()
    for kind, status, days in (
        (ImportKind.SHEET, ImportStatus.DONE, 30),
        (ImportKind.SHEET, ImportStatus.DONE, 6),
        (ImportKind.VOUCHER, ImportStatus.DONE, 8),
        (ImportKind.ADS, ImportStatus.FAILED, 0),
    ):
        finished = now - timedelta(days=days)
        db.add(ImportBatch(kind=kind, status=status, file_name="x", sha256="x", finished_at=finished))
    db.commit()
    sources = source_freshness(db, FreshnessSettings(sheet_days=7, voucher_days=7))
    assert {source.kind: (source.is_stale, source.last_import_at is None) for source in sources} == {
        ImportKind.TELEGRAM: (True, True),
        ImportKind.SHEET: (False, False),
        ImportKind.VOUCHER: (True, False),
        ImportKind.ATTENDANCE: (True, True),
        ImportKind.ADS: (True, True),
    }
    assert sources[1].last_import_at == now - timedelta(days=6)
    assert sources[1].limit_days == 7


TODAY = date(2026, 12, 29)


def test_old_export_that_is_uploaded_today_is_old_data(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """The last day inside the file counts; for the voucher list it is only told."""
    monkeypatch.setattr(freshness, "local_today", lambda: TODAY)
    monkeypatch.setattr(freshness, "utc_now", lambda: tashkent(TODAY, "12:00"))

    def add(kind: ImportKind, day: int, data_until: str | None = None) -> None:
        finished = tashkent(date(2026, 12, day), "09:00")
        batch = ImportBatch(
            kind=kind, status=ImportStatus.DONE, file_name="x", sha256="x", finished_at=finished
        )
        batch.options = {freshness.DATA_UNTIL: data_until} if data_until else {}
        db.add(batch)

    add(ImportKind.TELEGRAM, 26, "2026-12-26")
    add(ImportKind.TELEGRAM, 29, "2026-12-20")  # an older export does not make the newer data older
    add(ImportKind.ATTENDANCE, 29, "2026-12-20")
    add(ImportKind.VOUCHER, 29, "2026-12-01")
    add(ImportKind.SHEET, 24)
    add(ImportKind.ADS, 29, "2026-12-28")
    db.commit()
    sources = source_freshness(db, FreshnessSettings())
    assert {source.kind: (source.data_until, source.as_of, source.is_stale) for source in sources} == {
        ImportKind.TELEGRAM: (date(2026, 12, 26), date(2026, 12, 26), True),
        ImportKind.ATTENDANCE: (date(2026, 12, 20), date(2026, 12, 20), True),
        ImportKind.VOUCHER: (date(2026, 12, 1), TODAY, False),
        ImportKind.SHEET: (None, date(2026, 12, 24), False),
        ImportKind.ADS: (date(2026, 12, 28), date(2026, 12, 28), False),
    }


def test_last_day_inside_a_file(imports: Imports, db: Session) -> None:
    """A day from a wrong column does not outlive its correction."""
    header = ("Kampaniya", "Sarf, usd", "Sana", "Boshqa sana")
    file = xlsx(header, ("Massaj", 5, "2026-12-01", "2026-12-20"), ("SMM", 4, "2026-12-03", "2026-12-21"))
    columns = {"campaign": "kampaniya", "spend": "sarf usd"}
    for day, expected in (("boshqa sana", 21), ("sana", 3)):
        batch = imports.upload(file, kind=ImportKind.ADS, remap=True).batch
        imports.run(imports.agree(batch, columns=columns | {"day": day}))
        db.rollback()
        known = {source.kind: source.data_until for source in source_freshness(db, FreshnessSettings())}
        assert known[ImportKind.ADS] == date(2026, 12, expected)
    chats = [{"last_at": "2026-12-20T20:30:00+00:00"}, {"last_at": ""}]
    assert freshness.last_day_inside(ImportKind.TELEGRAM, {"chats": chats}) == date(2026, 12, 21)
    assert freshness.last_day_inside(ImportKind.TELEGRAM, {"chats": []}) is None
    assert freshness.last_day_inside(ImportKind.SHEET, {}) is None


def test_import_failure_is_not_an_api_error() -> None:
    """Failures end in the batch; only refusals of a request reach the user as an HTTP error."""
    assert not issubclass(ImportFailed, ApiError)


def test_workbook_with_several_sheets_counts_all_rows(imports: Imports) -> None:
    second = [HEADER, (1, "Rahimov Bek", "00 444 44 44", "Massaj", None)]
    done = imports.load(workbook({"Avgust": [HEADER, *PEOPLE], "Sentabr": second}))
    assert (done.rows_total, done.summary["sheets"]) == (4, ["Avgust", "Sentabr"])
