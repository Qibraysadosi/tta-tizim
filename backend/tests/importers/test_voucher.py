"""The voucher list: recognised columns, cleaned rows, and what a later export or attendance data changes."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sintetik.catalog import COURSES, DISTRICTS
from sintetik.files import write_attendance, write_sheet, write_vouchers
from sintetik.world import World, WorldConfig, build_world
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.seed import ensure_defaults
from app.models import Attendance, Course, ImportBatch, VoucherCitizen, VoucherGroup
from app.models.enums import CitizenOrigin, ImportKind, ImportStatus, NameLevel, VoucherStatus
from app.services.dictionaries import load_dictionaries
from app.services.importers import mapping, service
from app.services.importers.detect import detect
from app.services.importers.voucher import VoucherImporter
from app.services.normalize import parse_name
from tests.factories import make_citizen, make_group
from tests.importers.conftest import Imports
from tests.importers.helpers import Rows, csv_file, excel_time, save, workbook, xlsx

FIELDS = VoucherImporter.fields
TITLE = "Касб-ҳунарга ўқитиш ваучерлари (Фуқаролар аризалари)"
OURS, OTHERS = "Тошкент таълим академияси", "«Намуна касб маркази» НТМ"
COLUMNS = {
    "application_no": "Ариза рақами",
    "name": "Фуқаронинг Ф.И.Ш.",
    "phone": "Телефон рақами",
    "district": "Туман (шаҳар)",
    "institution": "Таълим муассасаси",
    "direction": "Йўналиш",
    "status": "Ҳолати",
    "added_on": "Тизимга қўшилган сана",
    "voucher_on": "Ваучер берилган сана",
    "group": "Гуруҳ рақами",
}


def person(name: str | None = "Каримова Дилноза Алишер қизи", **cells: Any) -> dict[str, Any]:
    """One row of the export; `cells` are values that matter to the test."""
    usual = {
        "phone": "+998 00 111-11-11",
        "district": "Яшнобод тумани",
        "institution": OURS,
        "direction": "Массаж",
        "status": "Ваучер берилган",
        "added_on": "01.10.2026",
        "voucher_on": "05.10.2026",
    }
    return {"name": name, **usual, **cells}


VALI = person("Алиев Вали Анвар ўғли", phone="+998 00 222-22-22", direction="Бухгалтерия")
SAID = person("Умаров Саид Ботир ўғли", phone="+998 00 333-33-33")


def table(people: Sequence[Mapping[str, Any]], without: Collection[str] = ()) -> Rows:
    """A sheet as the system writes it: title, empty row, header, people. Unused columns are left out."""
    used = {field for row in people for field in row} - set(without)
    fields = [field for field in COLUMNS if field in used]
    header = ("Т/р", *(COLUMNS[field] for field in fields))
    rows = [(number, *(row.get(field) for field in fields)) for number, row in enumerate(people, start=1)]
    return [(TITLE,), (), header, *rows]


def export(*people: Mapping[str, Any], without: Collection[str] = ()) -> bytes:
    return xlsx(*table(people, without))


@pytest.fixture
def courses(db: Session) -> dict[str, int]:
    """The dictionaries of a new installation; course name -> id."""
    ensure_defaults(db)
    db.commit()
    return dict(db.execute(select(Course.name, Course.id)).tuples().all())


@pytest.fixture
def imports(imports: Imports, courses: dict[str, int]) -> Imports:
    """Every import of this module finds the dictionaries filled."""
    return imports


def citizens(db: Session, *, active: bool | None = None) -> list[VoucherCitizen]:
    db.expire_all()
    query = select(VoucherCitizen).order_by(VoucherCitizen.id)
    if active is not None:
        query = query.where(VoucherCitizen.is_active.is_(active))
    return list(db.scalars(query))


def names(rows: Sequence[VoucherCitizen]) -> list[str | None]:
    return [row.last_name for row in rows]


def groups(db: Session) -> list[VoucherGroup]:
    db.expire_all()
    return list(db.scalars(select(VoucherGroup).order_by(VoucherGroup.id)))


def counts(batch: ImportBatch) -> tuple[int, int, int, int]:
    """(new, updated, skipped, wrong) rows of a finished import."""
    assert batch.status == ImportStatus.DONE, batch.summary
    return batch.rows_new, batch.rows_updated, batch.rows_skipped, batch.rows_error


# --- The whole synthetic export ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def world() -> World:
    return build_world(WorldConfig(end=date(2026, 12, 22), leads=300, citizens=120, groups=6, days=90))


CODES = {
    "Янги ариза": VoucherStatus.ARIZA,
    "Кўриб чиқилмоқда": VoucherStatus.ARIZA,
    "Ваучер берилган": VoucherStatus.BERILGAN,
    "Ўқимоқда": VoucherStatus.OQIYAPTI,
    "Ўқишни тугатган": VoucherStatus.TUGATGAN,
    "Ўқишдан четлаштирилган": VoucherStatus.BOSHQA,
    "Рад этилган": VoucherStatus.RAD_ETILGAN,
}


def test_every_citizen_of_the_world_is_stored_exactly(
    imports: Imports, db: Session, tmp_path: Path, world: World
) -> None:
    """The kind of the file, its columns and its statuses are all recognised without any correction."""
    content = write_vouchers(world, tmp_path / "vaucherlar.xlsx").read_bytes()
    batch = imports.load(content)
    assert (batch.kind, counts(batch)) == (ImportKind.VOUCHER, (120, 0, 0, 0))

    find = load_dictionaries(db)
    assert {row.application_no: _facts(row) for row in citizens(db)} == {
        citizen.application_no: (
            parse_name(citizen.person.official_name).full_name,
            [f"+998{citizen.phone}"] if citizen.phone else [],
            find.districts.find(DISTRICTS[citizen.person.district].name),
            citizen.is_ours,
            find.courses.find(COURSES[citizen.course].name),
            CODES[citizen.status],
            citizen.added_on,
            citizen.voucher_on,
            citizen.group.code if citizen.group else None,
        )
        for citizen in world.citizens
    }
    members = Counter(row.group_id for row in citizens(db) if row.group_id)
    assert {group.code: (group.course_id, members[group.id]) for group in groups(db)} == {
        group.code: (find.courses.find(COURSES[group.course].name), len(group.members))
        for group in world.groups
    }
    assert batch.summary == {
        "sheets": ["Рўйхат"],
        "skipped_sheets": [],
        "ours": sum(citizen.is_ours for citizen in world.citizens),
        "all_ours": False,
        "repeated_rows": 0,
        "unused_numbers": 0,
        "invalid_phones": 0,
        "invalid_dates": 0,
        "unknown_courses": 0,
        "unknown_districts": 0,
        "unknown_statuses": 0,
        "unknown_status_texts": [],
        "new_groups": 6,
        "joined": 0,
        "is_part": False,
        "left_out": 0,
        "not_in_file": 0,
        "last_day": max(citizen.added_on for citizen in world.citizens).isoformat(),
        "left_out_with_hours": 0,
    }
    again = imports.load(content)
    assert (counts(again), again.summary["new_groups"]) == ((0, 0, 120, 0), 0)


def _facts(row: VoucherCitizen) -> tuple[Any, ...]:
    person = (row.full_name, row.phones, row.district_id)
    application = (row.is_ours, row.course_id, row.status_code, row.added_on, row.voucher_on)
    return *person, *application, row.group.code if row.group else None


def test_voucher_list_is_told_from_other_files_of_the_centre(tmp_path: Path, world: World) -> None:
    assert detect(write_sheet(world, tmp_path / "jadval.xlsx")) == ImportKind.SHEET
    assert detect(write_attendance(world, tmp_path / "davomat.xlsx")) != ImportKind.VOUCHER
    # Days, groups and hours are what attendance sheets consist of, but here they are only details.
    people = [person(group="MAS-01"), VALI | {"group": "BUX-01"}]
    [_title, _empty, header, *rows] = table(people)
    content = xlsx(("22.12.2026",), (*header, "Ўтилган соат"), *((*row, 60) for row in rows))
    assert detect(save(tmp_path, content)) == ImportKind.VOUCHER


# --- Recognising columns ----------------------------------------------------------------------------------

SAMPLES = {
    "name": "Каримова Дилноза Алишер қизи",
    "last_name": "Каримова",
    "middle_name": "Алишер қизи",
    "application_no": "2026-000123",
    "phone": "+998001111111",
    "added_on": "01.10.2026",
    "voucher_on": "05.10.2026",
}


@pytest.mark.parametrize(
    "expected",
    [
        pytest.param(
            {
                "application_no": "Ариза рақами",
                "added_on": "Ариза санаси",
                "name": "Фуқаро Ф.И.Ш.",
                "phone": "Телефон рақами",
                "district": "Туман",
                "institution": "Ўқув маркази номи",
                "direction": "Касб номи",
                "voucher_on": "Ваучер берилган сана",
                "status": "Ҳолати",
                "group": "Гуруҳ",
            },
            id="cyrillic",
        ),
        pytest.param(
            {
                "last_name": "Фамилияси",
                "name": "Исми",
                "middle_name": "Отасининг исми",
                "district": "Туман (шаҳар)",
                "institution": "Таълим муассасаси",
                "direction": "Йўналиши",
                "status": "Ҳолат",
                "added_on": "Қўшилган сана",
                "voucher_on": "Берилган сана",
            },
            id="cyrillic, name in three columns",
        ),
        pytest.param(
            {
                "name": "Фукаронинг фамилияси, исми, отасининг исми",
                "district": "Яшаш тумани",
                "institution": "Укув маркази",
                "direction": "Йуналиш",
                "status": "Холати",
                "added_on": "Руйхатга олинган сана",
                "group": "Гурух",
            },
            id="cyrillic without special letters",
        ),
        pytest.param(
            {
                "application_no": "Ariza raqami",
                "name": "Fuqaroning F.I.Sh.",
                "phone": "Tel.",
                "district": "Tuman",
                "institution": "Ta'lim muassasasi",
                "direction": "Yo'nalish",
                "status": "Holati",
                "added_on": "Tizimga qo‘shilgan sana",
                "voucher_on": "Vaucher berilgan sana",
                "group": "Guruh raqami",
            },
            id="latin",
        ),
        pytest.param(
            {
                "name": "Ism",
                "district": "Hudud",
                "institution": "NTM",
                "direction": "Kurs",
                "status": "Status",
                "added_on": "Sana",
            },
            id="latin, short",
        ),
        pytest.param(
            {
                "application_no": "№ заявления",
                "added_on": "Дата подачи заявления",
                "name": "Ф.И.О. гражданина",
                "phone": "Контактный телефон",
                "district": "Район (город)",
                "institution": "Учебное заведение",
                "direction": "Направление обучения",
                "status": "Статус",
                "voucher_on": "Дата выдачи ваучера",
                "group": "Номер группы",
            },
            id="russian",
        ),
        pytest.param(
            {
                "last_name": "Фамилия",
                "name": "Имя",
                "middle_name": "Отчество",
                "district": "Район",
                "institution": "Образовательное учреждение",
                "direction": "Профессия",
                "status": "Состояние",
                "added_on": "Дата заявки",
                "voucher_on": "Дата выдачи",
            },
            id="russian, name in three columns",
        ),
    ],
)
def test_columns_are_recognised_in_any_language(tmp_path: Path, expected: dict[str, str]) -> None:
    content = xlsx(tuple(expected.values()), tuple(SAMPLES.get(field, "матн") for field in expected))
    assert suggested(tmp_path, content) == expected
    assert detect(save(tmp_path, content)) == ImportKind.VOUCHER


def test_similar_titles_do_not_mislead(tmp_path: Path) -> None:
    """Columns about somebody or something else stand before the right ones."""
    other = {
        "Масъул ходим Ф.И.Ш.": "Валиев Али",
        "Оилавий ҳолати": "Оилали",
        "Ариза ҳолати": "Тасдиқланган",
        "Ногиронлик гуруҳи": "2",
        "Бандлик маркази": "Яшнобод",
        "Муассаса жойлашган туман": "Чилонзор",
        "Курс бошланган сана": "10.10.2026",
        "Ваучер амал қилиш муддати (сана)": "05.01.2027",
        "Сертификат берилган сана": "20.12.2026",
        "Ариза берилган сана": "30.09.2026",
    }
    right = {
        "name": "Ф.И.Ш.",
        "status": "Ўқиш ҳолати",
        "institution": "Таълим муассасаси",
        "district": "Яшаш тумани",
        "direction": "Касби",
        "added_on": "Тизимга киритилган вақти",
        "group": "Гуруҳ рақами",
    }
    row = (*other.values(), *(SAMPLES.get(field, "матн") for field in right))
    assert suggested(tmp_path, xlsx((*other, *right.values()), row)) == right


def test_number_of_the_application_below_a_common_title(tmp_path: Path) -> None:
    top = ("Т/р", "Ариза маълумотлари", None, "Фуқаронинг Ф.И.Ш.", "Аризачи рақами", "Таълим муассасаси")
    below = (None, "Рақами", "Санаси")
    found = suggested(
        tmp_path, xlsx(top, below, (1, "S-00001", "01.10.2026", "Алиев Вали", "001111111", OURS))
    )
    assert found["application_no"] == "Ариза маълумотлари Рақами"
    assert found["added_on"] == "Ариза маълумотлари Санаси"
    assert found["phone"] == "Аризачи рақами"


def suggested(folder: Path, content: bytes) -> dict[str, str]:
    """Titles of the columns that the wizard offers for the fields."""
    with mapping.open_tables(save(folder, content), FIELDS) as source:
        headers = source.headers()
        found = mapping.suggest(headers.values(), source.samples(), FIELDS)
    return {field: headers[key].title for field, key in found.items()}


def test_identity_documents_and_birth_dates_never_reach_the_wizard(imports: Imports, db: Session) -> None:
    """Not even a JShShIR under a title that says nothing about it."""
    private = {
        "Туғилган санаси": "05.05.1999",
        "Дата рождения": "05.05.1999",
        "Паспорт": "AA0000000",
        "Серияси ва рақами": "AA0000000",
        "ЖШШИР": "30101990000000",
        "Шахсни тасдиқловчи ҳужжат": "AA0000000",
        "Фуқаро ID рақами": 30101990000000,
    }
    content = xlsx(("Ф.И.Ш.", *private, "Муассаса"), ("Алиев Вали", *private.values(), OURS))
    preview = service.preview(db, imports.upload(content).batch.id)
    assert [(header.title, header.samples) for header in preview.headers] == [
        ("Ф.И.Ш.", ["Алиев Вали"]),
        ("Муассаса", [OURS]),
    ]


@pytest.mark.parametrize("number", ["AA 0000000", "АА0000000", "30101990000000", "3 010199 000 0000"])
def test_number_of_a_document_is_known_by_its_form(imports: Imports, db: Session, number: str) -> None:
    content = xlsx(("Ҳужжат рақами", "Ф.И.Ш.", "Муассаса"), (number, "Алиев Вали", OURS))
    page = service.preview(db, imports.upload(content, kind=ImportKind.VOUCHER).batch.id)
    assert [header.title for header in page.headers] == ["Ф.И.Ш.", "Муассаса"]


@pytest.mark.parametrize("below", [("Фамилияси", "Исми", "Отасининг исми"), None])
def test_one_title_over_a_name_in_three_columns(
    imports: Imports, db: Session, below: tuple[str, ...] | None
) -> None:
    rows: Rows = [
        ("№", "Ф.И.Ш.", None, None, "Муассаса", "Йўналиш"),
        *([(None, *below, None, None)] if below else []),
        (1, "Каримова", "Дилноза", "Алишер қизи", OURS, "Массаж"),
        (2, "Алиев", "Вали", "Анвар ўғли", OURS, "Массаж"),
    ]
    imports.load(xlsx(*rows), kind=ImportKind.VOUCHER)
    assert [row.raw_name for row in citizens(db)] == ["Каримова Дилноза Алишер қизи", "Алиев Вали Анвар ўғли"]


@pytest.mark.parametrize("first_table", [1, 15], ids=["short first table", "long first table"])
def test_second_table_with_its_columns_in_another_order(imports: Imports, first_table: int) -> None:
    """One of the tables was left out before, or read with the columns of the other one."""
    header = ("Ф.И.Ш.", "Телефон", "Йўналиш", "Муассаса")
    people = [
        (f"Алиев Вали {chr(1040 + i) * 3}", "+998 00 111-11-11", "Массаж", OURS) for i in range(first_table)
    ]
    swapped = [
        ("Ф.И.Ш.", "Йўналиш", "Телефон", "Муассаса"),
        ("Умаров Саид", "Массаж", "+998 00 222-22-22", OURS),
    ]
    batch = imports.load(xlsx(header, *people, (), *swapped))
    assert (batch.status, batch.summary["code"]) == (ImportStatus.FAILED, "second_table")


def test_same_header_with_another_word_goes_on(imports: Imports, db: Session) -> None:
    rows: Rows = [
        ("Т/р", "Ф.И.Ш.", "Телефон", "Муассаса"),
        (1, "Каримова Дилноза", "+998 00 111-11-11", OURS),
        ("Т/р", "Ф.И.Ш.", "Телефон рақами", "Муассаса"),
        (2, "Алиев Вали", "+998 00 222-22-22", OURS),
    ]
    batch = imports.load(xlsx(*rows))
    assert (counts(batch), batch.errors) == ((2, 0, 0, 0), [])
    assert [row.phones for row in citizens(db)] == [["+998001111111"], ["+998002222222"]]


def test_letters_lost_in_the_old_encoding(imports: Imports) -> None:
    """Excel saves "Қодиров" as "?одиров" when a CSV file is not UTF-8."""
    text = csv_file(*table([person(), VALI]), delimiter=";").decode().encode("cp1251", errors="replace")
    failed = imports.upload(text, kind=ImportKind.VOUCHER).batch
    assert (failed.status, failed.summary["code"]) == (ImportStatus.FAILED, "file_letters_lost")


# --- Statuses ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "texts"),
    [
        (
            "ariza",
            "Янги ариза|Yangi|Кўриб чиқилмоқда|Ариза қабул қилинган|Кутилмоқда|Новая заявка|На рассмотрении",
        ),
        ("berilgan", "Ваучер берилган|Vaucher berildi|Берилган|Ариза тасдиқланган|Ваучер выдан|Одобрено"),
        ("oqiyapti", "Ўқимоқда|O'qiyapti|Ўқув жараёнида|Ўқишни бошлаган|Обучается|На обучении"),
        (
            "tugatgan",
            "Ўқишни тугатган|O‘qishni tugatdi|Сертификат берилган|Ўқиш якунланган|Обучение завершено",
        ),
        ("rad_etilgan", "Рад этилган|Ариза рад этилган|Ваучер бекор қилинган|Отказано|Отклонена|Аннулирован"),
        (
            "boshqa",
            "Ўқишдан четлаштирилган|Тугатмаган|Ўқишга келмаган|Ваучер муддати ўтган|Отчислен|Не завершил",
        ),
        (None, "Ваучер берилмаган|Ўқишни бошламаган|Направлен на обучение|Ўқишга қабул қилинган|1-босқич"),
    ],
)
def test_code_is_suggested_for_a_status(code: str | None, texts: str) -> None:
    [spec] = [spec for spec in FIELDS if spec.kind == "status"]
    found = {text: mapping.suggest_code(spec, mapping.value_key(text)) for text in texts.split("|")}
    assert found == dict.fromkeys(texts.split("|"), code)


def test_status_without_an_answer_is_reported(imports: Imports, db: Session) -> None:
    people = [person(status="Имтиҳонда"), VALI | {"status": "Имтиҳонда"}, SAID | {"status": "Захирада"}]
    batch = imports.load(
        export(*people, person("Раҳимов Бек", status="-")), values={"status": {"Захирада": "boshqa"}}
    )
    assert [(row.raw_status, row.status_code) for row in citizens(db)] == [
        ("Имтиҳонда", None),
        ("Имтиҳонда", None),
        ("Захирада", VoucherStatus.BOSHQA),
        (None, None),
    ]
    assert (batch.summary["unknown_statuses"], batch.summary["unknown_status_texts"]) == (2, ["Имтиҳонда"])


def test_status_text_of_a_single_row_is_only_counted(imports: Imports) -> None:
    """In a short file with a wrong column these are names, and the summary stays in the history for ever."""
    people = [person(status="Валиев Али"), VALI | {"status": "Имтиҳонда"}, SAID | {"status": "Имтиҳонда"}]
    summary = imports.load(export(*people)).summary
    assert (summary["unknown_statuses"], summary["unknown_status_texts"]) == (3, ["Имтиҳонда"])


def test_texts_of_a_column_that_is_no_status_are_not_listed(imports: Imports) -> None:
    """Somebody chose the column with names for the status: the summary must not quote them."""
    people = [person(f"Алиев Вали {chr(65 + i) * 3} ўғли", status=f"Одам {i}") for i in range(21)]
    summary = imports.load(export(*people)).summary
    assert (summary["unknown_statuses"], summary["unknown_status_texts"]) == (21, [])


# --- Cleaning ---------------------------------------------------------------------------------------------


def test_row_is_cleaned_and_keeps_what_was_typed(
    imports: Imports, db: Session, courses: dict[str, int]
) -> None:
    row = person(
        "КАРИМОВА  ДИЛНОЗА АЛИШЕР ҚИЗИ",
        application_no="S-00017",
        phone="00 111-11-11; +998 (00) 222 22 22",
        added_on=excel_time(2026, 10, 1, 23, 45),
        group="МАС-01",
    )
    batch = imports.load(export(row))
    [citizen], [group] = citizens(db), groups(db)
    assert {column.name: getattr(citizen, column.name) for column in VoucherCitizen.__table__.columns} == {
        "id": citizen.id,
        "row_key": citizen.row_key,
        "origin": CitizenOrigin.VOUCHER,
        "application_no": "S-00017",
        "raw_name": "КАРИМОВА ДИЛНОЗА АЛИШЕР ҚИЗИ",
        "full_name": "Karimova Dilnoza Alisher qizi",
        "last_name": "Karimova",
        "first_name": "Dilnoza",
        "middle_name": "Alisher qizi",
        "name_key": "dilnuza karimuva",
        "name_level": NameLevel.FULL,
        "phones": ["+998001111111", "+998002222222"],
        "raw_district": "Яшнобод тумани",
        "district_id": load_dictionaries(db).districts.find("Yashnobod"),
        "institution": OURS,
        "is_ours": True,
        "raw_direction": "Массаж",
        "course_id": courses["Massaj"],
        "raw_status": "Ваучер берилган",
        "status_code": VoucherStatus.BERILGAN,
        "added_on": date(2026, 10, 1),
        "voucher_on": date(2026, 10, 5),
        "is_active": True,
        "group_id": group.id,
        "import_batch_id": batch.id,
        "created_at": citizen.created_at,
        "updated_at": citizen.updated_at,
    }
    assert {column.name: getattr(group, column.name) for column in VoucherGroup.__table__.columns} == {
        "id": group.id,
        "code": "МАС-01",
        "raw_direction": "Массаж",
        "course_id": courses["Massaj"],
        "starts_on": None,
        "ends_on": None,
        "planned_hours": 120,
        "held_hours": 0,
        "import_batch_id": batch.id,
        "created_at": group.created_at,
        "updated_at": group.updated_at,
    }


def test_partly_wrong_file(imports: Imports, db: Session) -> None:
    batch = imports.load(
        export(
            person(phone="-", voucher_on="-"),
            person(None),
            person("???"),
            VALI | {"phone": "00 222 22", "added_on": "31.02.2026", "direction": "Астрономия"},
            SAID | {"district": "Атлантида", "voucher_on": "2026 йил"},
            person("Собиров Нодир", institution=OTHERS, direction="Пайвандчи", district="Атлантида"),
            person("Раҳимов Бек", institution=None, direction="-", district="-", status=None),
        )
    )
    assert counts(batch) == (5, 0, 0, 2)
    assert [(error["row"], error["column"], error["code"], error["params"]) for error in batch.errors] == [
        (5, "name", "no_name", {"sheet": "Varaq"}),
        (6, "name", "no_name", {"sheet": "Varaq"}),
        (7, "added_on", "date_invalid", {"sheet": "Varaq"}),
        (7, "phone", "phone_invalid", {"sheet": "Varaq"}),
        (8, "voucher_on", "date_invalid", {"sheet": "Varaq"}),
    ]
    # What other institutions teach, and where, is not in our dictionaries and never will be.
    problems = (
        "ours",
        "invalid_phones",
        "invalid_dates",
        "unknown_courses",
        "unknown_districts",
        "unknown_statuses",
    )
    assert [batch.summary[name] for name in problems] == [3, 1, 2, 1, 1, 0]
    assert [(row.last_name, row.phones, row.added_on, row.voucher_on) for row in citizens(db)] == [
        ("Karimova", [], date(2026, 10, 1), None),
        ("Aliyev", [], None, date(2026, 10, 5)),
        ("Umarov", ["+998003333333"], date(2026, 10, 1), None),
        ("Sobirov", ["+998001111111"], date(2026, 10, 1), date(2026, 10, 5)),
        ("Rahimov", ["+998001111111"], date(2026, 10, 1), date(2026, 10, 5)),
    ]
    assert [row.raw_direction for row in citizens(db)][-1] is None


@pytest.mark.parametrize("without", [(), ("institution",)], ids=["with institutions", "all are ours"])
def test_lines_below_the_list_are_no_applications(
    imports: Imports, db: Session, without: tuple[str, ...]
) -> None:
    """Without a column of numbers they stand in the column of the names."""
    [title, _empty, header, *rows] = table([person(), VALI], without)
    below = ["Рўйхат 22.12.2026 да тузилди", "Масъул ходим: Каримова Д. А.", "Директор"]
    sheet = [title, *((*row[1:],) for row in (header, *rows)), *((text,) for text in below)]
    batch = imports.load(xlsx(*sheet))
    assert (counts(batch), batch.summary["ours"]) == ((2, 0, 3, 0), 2)
    assert names(citizens(db)) == ["Karimova", "Aliyev"]
    assert [(error["row"], error["code"]) for error in batch.errors] == [(n, "only_name") for n in (5, 6, 7)]


def test_few_columns_do_not_tell_a_signature_from_a_person(imports: Imports, db: Session) -> None:
    """Whoever has no phone would be left out, and a complete list would even let go who was there before."""
    rows = ("Алиев Вали", "00 111 11 11"), ("Умаров Саид", None), ("Каримова Дилноза", None)
    batch = imports.upload(xlsx(("Ф.И.Ш.", "Телефон"), *rows), kind=ImportKind.VOUCHER).batch
    batch = imports.run(imports.agree(batch, columns={"name": "f i sh", "phone": "telefon"}))
    assert (counts(batch), names(citizens(db))) == ((3, 0, 0, 0), ["Aliyev", "Umarov", "Karimova"])


def test_list_of_nothing_but_names_is_read(imports: Imports, db: Session) -> None:
    content = xlsx(("Фуқаронинг Ф.И.Ш.", "Телефон"), ("Алиев Вали", "00 111 11 11"), ("Умаров Саид", None))
    batch = imports.upload(content, kind=ImportKind.VOUCHER).batch
    batch = imports.run(imports.agree(batch, columns={"name": "fuqaroning f i sh"}))
    assert (counts(batch), names(citizens(db))) == ((2, 0, 0, 0), ["Aliyev", "Umarov"])


def test_file_without_a_single_name_changes_nothing(imports: Imports, db: Session) -> None:
    imports.load(export(person(), VALI))
    broken = imports.load(export(person("???"), person("12")))
    assert (broken.status, broken.summary["code"]) == (ImportStatus.FAILED, "all_rows_failed")
    assert names(citizens(db, active=True)) == ["Karimova", "Aliyev"]


@pytest.mark.parametrize(
    ("header", "row"),
    [
        (("Фамилияси", "Исми", "Отасининг исми"), ("Каримова", "Дилноза", "Алишер қизи")),
        (("Фамилияси", "Исми", "Отасининг исми"), ("КАРИМОВА", "ДИЛНОЗА", "АЛИШЕР")),
        (("Фамилия", "Ф.И.О.", "Отчество"), ("Каримова", "Каримова Дилноза Алишер қизи", "Алишер қизи")),
    ],
)
def test_name_from_several_columns(
    imports: Imports, db: Session, header: tuple[str, ...], row: tuple[str, ...]
) -> None:
    imports.load(xlsx((*header, "Муассаса"), (*row, OURS)))
    [citizen] = citizens(db)
    parsed = parse_name(citizen.raw_name)
    assert (citizen.last_name, citizen.first_name, parsed.middle_key) == ("Karimova", "Dilnoza", "alisher")


# --- Our institution --------------------------------------------------------------------------------------


def test_ours_are_recognised_by_any_name_of_the_institution(imports: Imports, db: Session) -> None:
    texts = (OURS, "Toshkent ta’lim akademiyasi", "«TTA» NTM", OTHERS, None)
    people = [person(f"Алиев Вали {chr(65 + i) * 3} ўғли", institution=text) for i, text in enumerate(texts)]
    batch = imports.load(export(*people))
    assert [(row.institution, row.is_ours) for row in citizens(db)] == [
        (OURS, True),
        ("Toshkent ta’lim akademiyasi", True),
        ("«TTA» NTM", True),
        (OTHERS, False),
        (None, False),
    ]
    assert (batch.summary["ours"], batch.summary["all_ours"]) == (3, False)


def test_list_without_institutions_is_all_ours(imports: Imports, db: Session) -> None:
    batch = imports.load(export(person(), VALI, without=["institution"]))
    assert [(row.institution, row.is_ours) for row in citizens(db)] == [(None, True)] * 2
    assert (batch.summary["ours"], batch.summary["all_ours"]) == (2, True)


# --- Groups -----------------------------------------------------------------------------------------------


def test_groups_are_created_once_and_only_for_our_citizens(
    imports: Imports, db: Session, courses: dict[str, int]
) -> None:
    """Every institution has a "1-guruh"; one code in two alphabets is one group."""
    batch = imports.load(
        export(
            person("Собиров Нодир", institution=OTHERS, group="1-гуруҳ", direction="Пайвандчи"),
            person(group="1-guruh"),
            SAID | {"group": "1-ГУРУҲ"},
            VALI | {"group": 7},
            person("Раҳимов Бек", group="Гуруҳга бириктирилмаган"),
            person("Раҳимов Али", group="-"),
        )
    )
    assert [(group.code, group.raw_direction, group.course_id) for group in groups(db)] == [
        ("1-guruh", "Массаж", courses["Massaj"]),
        ("7", "Бухгалтерия", courses["Buxgalteriya"]),
    ]
    first, second = groups(db)
    assert [row.group_id for row in citizens(db)] == [None, first.id, first.id, second.id, None, None]
    assert batch.summary["new_groups"] == 2


def test_known_group_keeps_its_data_and_gets_what_is_missing(
    imports: Imports, db: Session, courses: dict[str, int]
) -> None:
    make_group(db, "MAS-01", raw_direction="Массажчи (3-разряд)")
    make_group(db, "BUX-01", raw_direction="Ҳисобчи", course_id=courses["Buxgalteriya"])
    db.commit()
    batch = imports.load(export(person(group="МАС-01"), SAID | {"group": "BUX-01"}))
    assert [(group.code, group.raw_direction, group.course_id) for group in groups(db)] == [
        ("MAS-01", "Массажчи (3-разряд)", courses["Massaj"]),
        ("BUX-01", "Ҳисобчи", courses["Buxgalteriya"]),
    ]
    assert batch.summary["new_groups"] == 0


def test_overlong_group_code_is_cut_and_found_again(imports: Imports, db: Session) -> None:
    content = export(person(group="G" * 200))
    imports.load(content)
    assert counts(imports.load(content)) == (0, 0, 1, 0)
    assert [group.code for group in groups(db)] == ["G" * 120]


def attend(db: Session, citizen: VoucherCitizen, group: VoucherGroup, *days: int) -> None:
    """Four hours on each of these days of November."""
    db.add_all(
        Attendance(citizen_id=citizen.id, group_id=group.id, day=date(2026, 11, day), hours=4) for day in days
    )
    db.commit()


def test_group_changes_with_the_list_but_an_attended_one_is_not_lost(imports: Imports, db: Session) -> None:
    imports.load(export(person(group="A"), VALI | {"group": "A"}, SAID | {"group": "A"}))
    old = groups(db)[0]
    dilnoza, _vali, said = citizens(db)
    attend(db, dilnoza, old, 2)
    attend(db, said, old, 2)
    batch = imports.load(export(person(group=None), VALI | {"group": None}, SAID | {"group": "B"}))
    assert counts(batch) == (0, 2, 1, 0)
    assert [row.group and row.group.code for row in citizens(db)] == ["A", None, "B"]


# --- A later export ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("without", [(), ("application_no",)], ids=["with numbers", "without numbers"])
def test_later_export_updates_the_same_rows(imports: Imports, db: Session, without: tuple[str, ...]) -> None:
    dilnoza, vali = person(application_no="A-15"), VALI | {"application_no": "A-90"}
    first = imports.load(
        export(dilnoza | {"voucher_on": None, "status": "Янги ариза"}, vali, without=without)
    )
    before = [(row.id, row.row_key) for row in citizens(db)]

    changed = {"status": "Ўқимоқда", "phone": "00 444 44 44", "group": "MAS-01", "district": "-"}
    second = imports.load(export(vali, dilnoza | changed, without=without))
    assert counts(second) == (0, 1, 1, 0)
    rows = citizens(db)
    assert [(row.id, row.row_key) for row in rows] == before
    assert [(row.status_code, row.phones, row.voucher_on, row.import_batch_id) for row in rows] == [
        (VoucherStatus.OQIYAPTI, ["+998004444444"], date(2026, 10, 5), second.id),
        (VoucherStatus.BERILGAN, ["+998002222222"], date(2026, 10, 5), first.id),
    ]
    assert (rows[0].raw_district, rows[0].district_id) == (None, None)
    assert rows[0].group
    assert rows[0].group.code == "MAS-01"


def test_application_number_survives_any_correction(imports: Imports, db: Session) -> None:
    imports.load(export(person("Каримва Дилноза", application_no="A-15"), VALI | {"application_no": "A-90"}))
    before = [row.id for row in citizens(db)]
    corrected = person(application_no="a-15", direction="Бухгалтерия", added_on="02.10.2026")
    assert counts(imports.load(export(corrected, VALI | {"application_no": "A-90"}))) == (0, 1, 1, 0)
    assert [(row.id, row.last_name) for row in citizens(db)] == list(
        zip(before, ("Karimova", "Aliyev"), strict=True)
    )


def test_corrected_surname_without_a_number_replaces_the_old_row(imports: Imports, db: Session) -> None:
    imports.load(export(person("Каримва Дилноза Алишер қизи"), VALI))
    batch = imports.load(export(person(), VALI))
    assert (counts(batch), batch.summary["left_out"]) == ((1, 0, 1, 0), 1)
    assert names(citizens(db, active=True)) == ["Aliyev", "Karimova"]


def test_columns_that_a_file_does_not_have_stay_as_they_were(imports: Imports, db: Session) -> None:
    imports.load(export(person(group="MAS-01"), VALI))
    without = ("phone", "district", "status", "voucher_on", "group")
    assert counts(imports.load(export(person(), VALI, without=without))) == (0, 0, 2, 0)
    [dilnoza, _vali] = citizens(db)
    assert (dilnoza.phones, dilnoza.status_code) == (["+998001111111"], VoucherStatus.BERILGAN)
    assert dilnoza.group_id == groups(db)[0].id


def test_two_applications_of_one_person_are_two_rows(imports: Imports) -> None:
    """Another day, course or institution makes another application; with numbers, a number is enough."""
    by_facts = (person(), person(added_on="01.02.2026"), person(direction="SMM"), person(institution=OTHERS))
    by_number = (VALI | {"application_no": "A-15"}, VALI | {"application_no": "A-90"})
    assert counts(imports.load(export(*by_facts, *by_number))) == (6, 0, 0, 0)


def test_repeated_application_counts_once_with_the_furthest_state(imports: Imports, db: Session) -> None:
    statuses = ("Рад этилган", "Ўқимоқда", "Янги ариза")
    batch = imports.load(export(*(person(status=status) for status in statuses)))
    assert (counts(batch), batch.summary["repeated_rows"]) == ((1, 0, 2, 0), 2)
    assert [row.status_code for row in citizens(db)] == [VoucherStatus.OQIYAPTI]


# --- Which number is a key --------------------------------------------------------------------------------


def test_column_that_numbers_the_rows_is_no_application_number(imports: Imports, db: Session) -> None:
    """The user chose "Т/р". In the next file the numbers stand beside other people."""
    columns = {"name": "fuqaroning f i sh", "institution": "talim muassasasi", "application_no": "t r"}
    first = imports.load(export(person(), VALI, SAID), columns=columns)
    assert (counts(first), first.summary["unused_numbers"]) == ((3, 0, 0, 0), 3)
    before = {row.id: row.last_name for row in citizens(db)}
    second = imports.load(export(person("Раҳимов Бек"), SAID, VALI, person()))
    assert counts(second) == (1, 0, 3, 0)
    assert {row.id: row.last_name for row in citizens(db)[:3]} == before
    assert {row.application_no for row in citizens(db)} == {None}


def test_number_shared_by_different_people_is_no_key(imports: Imports, db: Session) -> None:
    """It is not stored either: an attendance sheet would find the wrong person by it."""
    people = [person(application_no="77"), VALI | {"application_no": "77"}, SAID | {"application_no": "1500"}]
    first = imports.load(export(*people))
    assert (counts(first), first.summary["unused_numbers"]) == ((3, 0, 0, 0), 2)
    assert counts(imports.load(export(*reversed(people)))) == (0, 0, 3, 0)
    assert [row.application_no for row in citizens(db)] == [None, None, "1500"]


def test_rows_survive_when_the_file_gets_application_numbers(imports: Imports, db: Session) -> None:
    """The keys of all rows change, yet nobody is doubled and nobody loses attendance."""
    olga = person("Ким Ольга", direction="Астрономия")  # neither a father nor a known course to go by
    imports.load(export(person(group="A"), VALI, olga))
    before = [row.id for row in citizens(db)]
    attend(db, citizens(db)[0], groups(db)[0], 2)
    numbers = ("A-15", "A-90", "B-7")
    people = (person(group="A"), VALI, olga)
    numbered = export(*(row | {"application_no": no} for row, no in zip(people, numbers, strict=True)))
    batch = imports.load(numbered)
    assert (counts(batch), batch.summary["joined"], batch.summary["left_out"]) == ((0, 3, 0, 0), 3, 0)
    assert [(row.id, row.application_no) for row in citizens(db)] == list(zip(before, numbers, strict=True))
    assert counts(imports.load(numbered)) == (0, 0, 3, 0)


def test_another_application_of_the_same_person_is_not_the_old_one(imports: Imports, db: Session) -> None:
    """The finished application has left the list; the new one must not inherit its lessons."""
    imports.load(export(person(status="Ўқишни тугатган", added_on="01.02.2026", group="A"), VALI))
    batch = imports.load(export(person(status="Янги ариза", application_no="A-15"), VALI))
    assert (counts(batch), batch.summary["left_out"]) == ((1, 0, 1, 0), 1)
    assert [(row.last_name, row.added_on) for row in citizens(db, active=False)] == [
        ("Karimova", date(2026, 2, 1))
    ]


# --- Students who are known from attendance ---------------------------------------------------------------


def student(db: Session, name: str, group: str | None = None, **values: Any) -> VoucherCitizen:
    """Somebody whom an attendance sheet named before the voucher list did, with one lesson."""
    row = make_citizen(db, name, origin=CitizenOrigin.ATTENDANCE, **values)
    known = db.scalar(select(VoucherGroup).where(VoucherGroup.code == group)) if group else None
    row.group = known or make_group(db, group or f"G{row.id}")
    attend(db, row, row.group, 2)
    return row


def test_student_known_from_attendance_is_completed(
    imports: Imports, db: Session, courses: dict[str, int]
) -> None:
    by_group = student(db, "Karimova Dilnoza Alisher qizi", "MAS-01")
    by_course = student(db, "Алиев Вали", "BUX-01", course_id=courses["Buxgalteriya"])
    by_name = student(db, "Умаров Саид Ботир ўғли", "MAS-02")
    ids = [by_group.id, by_course.id, by_name.id]
    batch = imports.load(export(person(group="MAS-01"), VALI, SAID))
    assert (counts(batch), batch.summary["joined"]) == ((0, 3, 0, 0), 3)
    rows = citizens(db)
    assert [row.id for row in rows] == ids
    assert [(row.origin, row.status_code, row.raw_name) for row in rows] == [
        (CitizenOrigin.VOUCHER, VoucherStatus.BERILGAN, "Каримова Дилноза Алишер қизи"),
        (CitizenOrigin.VOUCHER, VoucherStatus.BERILGAN, "Алиев Вали Анвар ўғли"),
        (CitizenOrigin.VOUCHER, VoucherStatus.BERILGAN, "Умаров Саид Ботир ўғли"),
    ]
    assert [row.group and row.group.code for row in rows] == ["MAS-01", "BUX-01", "MAS-02"]
    assert set(db.scalars(select(Attendance.citizen_id))) == set(ids)
    assert counts(imports.load(export(person(group="MAS-01"), VALI, SAID))) == (0, 0, 3, 0)


def test_the_same_group_decides_between_two_applications(imports: Imports, db: Session) -> None:
    """The attendance sheet does not say what the group learns, so the course cannot help."""
    known = student(db, "Каримова Дилноза Алишер қизи", "BUX-01")
    imports.load(export(person(group="MAS-01"), person(direction="Бухгалтерия", group="BUX-01")))
    assert [(row.id == known.id, row.raw_direction) for row in citizens(db)] == [
        (True, "Бухгалтерия"),
        (False, "Массаж"),
    ]


@pytest.mark.parametrize(
    ("name", "people"),
    [
        pytest.param("Каримова Дилноза Вали қизи", [person()], id="another father"),
        pytest.param("Каримова Дилноза Алишер қизи", [person(direction="SMM")], id="another course"),
        pytest.param("Каримова Дилноза", [person(direction="Астрономия")], id="nothing but the name"),
        pytest.param("Каримова Дилноза", [person(group="MAS-02")], id="another group"),
        pytest.param("Каримова Дилноза", [person(institution=OTHERS)], id="another institution"),
        pytest.param(
            "Каримова Дилноза", [person(), person("Каримова Дилноза Вали қизи")], id="two candidates"
        ),
        pytest.param("Дилноза", [person("Дилноза")], id="no surname"),
    ],
)
def test_in_doubt_students_are_not_joined(
    imports: Imports, db: Session, courses: dict[str, int], name: str, people: list[dict[str, Any]]
) -> None:
    known = student(db, name, "MAS-01", course_id=courses["Massaj"])
    before = known.row_key
    batch = imports.load(export(*people))
    assert (counts(batch), batch.summary["joined"]) == ((len(people), 0, 0, 0), 0)
    assert (citizens(db)[0].row_key, citizens(db)[0].origin) == (before, CitizenOrigin.ATTENDANCE)


def test_two_students_and_one_application_are_not_joined(imports: Imports, db: Session) -> None:
    """Either of them could be the applicant."""
    for group in ("MAS-01", "MAS-02"):
        student(db, "Каримова Дилноза Алишер қизи", group)
    batch = imports.load(export(person()))
    assert (counts(batch), batch.summary["joined"]) == ((1, 0, 0, 0), 0)


def test_doubled_student_becomes_one_again(imports: Imports, db: Session) -> None:
    """The journal could not tell who it is as long as the list did not name the group."""
    double = student(db, "Каримова Дилноза", "MAS-01").id
    imports.load(export(person()))
    assert len(citizens(db)) == 2
    batch = imports.load(export(person(group="MAS-01")))
    assert (counts(batch), batch.summary["joined"]) == ((0, 0, 1, 0), 1)
    [citizen] = citizens(db)
    assert (citizen.origin, citizen.id != double) == (CitizenOrigin.VOUCHER, True)
    assert db.scalars(select(Attendance.citizen_id)).all() == [citizen.id]


def test_two_people_with_lessons_in_one_group_are_not_merged(imports: Imports, db: Session) -> None:
    imports.load(export(person(group="MAS-01")))
    attend(db, citizens(db)[0], groups(db)[0], 2)
    student(db, "Каримова Дилноза", "MAS-01")
    batch = imports.load(export(person(group="MAS-01")))
    assert (counts(batch), batch.summary["joined"], len(citizens(db))) == ((0, 0, 1, 0), 0, 2)


def test_corrected_day_of_the_application_keeps_the_lessons(imports: Imports, db: Session) -> None:
    imports.load(export(person(group="A"), VALI | {"group": "A"}))
    [before, vali] = citizens(db)
    attend(db, before, groups(db)[0], 2)
    attend(db, vali, groups(db)[0], 2)
    batch = imports.load(export(person(group="A", added_on="02.10.2026"), VALI | {"group": "A"}))
    assert (counts(batch), batch.summary["joined"]) == ((0, 1, 1, 0), 1)
    # A new surname cannot be recognised, but the result says that hours are left behind.
    batch = imports.load(export(person(group="A", added_on="02.10.2026"), person("Алиева Вали", group="A")))
    assert (batch.summary["left_out"], batch.summary["left_out_with_hours"]) == (1, 1)


# --- Full list or addition --------------------------------------------------------------------------------


def test_missing_citizens_stop_counting_but_students_stay(imports: Imports, db: Session) -> None:
    imports.load(export(person(), VALI, SAID))
    student(db, "Раҳимов Бек", "MAS-01")
    second = imports.load(export(SAID))
    assert (counts(second), second.summary["left_out"]) == ((0, 0, 1, 0), 2)
    assert names(citizens(db, active=True)) == ["Umarov", "Rahimov"]

    third = imports.load(export(SAID, VALI))
    assert (counts(third), third.summary["left_out"]) == ((0, 1, 1, 0), 0)
    assert names(citizens(db, active=False)) == ["Karimova"]


def test_partial_list_only_adds(imports: Imports, db: Session) -> None:
    imports.load(export(person()))
    batch = imports.upload(export(VALI), remap=True).batch
    done = imports.run(imports.agree(batch, options={"full_snapshot": False}))
    assert (counts(done), done.summary["left_out"]) == ((1, 0, 0, 0), 0)
    assert names(citizens(db, active=True)) == ["Karimova", "Aliyev"]


def test_all_sheets_with_a_list_are_read(imports: Imports, db: Session) -> None:
    group_sheet: Rows = [("Гуруҳ рақами", "Йўналиш", "Бошланган сана"), ("MAS-01", "Массаж", "01.11.2026")]
    content = workbook(
        {
            "Яшнобод": table([person(), VALI]),
            "Қибрай": table([SAID]),
            "Гуруҳлар": group_sheet,
            "Эслатма": [("x",)],
        }
    )
    batch = imports.load(content)
    assert (counts(batch), batch.summary["sheets"]) == ((3, 0, 0, 0), ["Яшнобод", "Қибрай"])
    assert batch.summary["skipped_sheets"] == ["Эслатма", "Гуруҳлар"]


def test_csv_export(imports: Imports, db: Session) -> None:
    rows = table([person(), VALI])
    batch = imports.load(csv_file(*rows, delimiter=";", encoding="utf-8-sig"))
    assert (batch.kind, counts(batch)) == (ImportKind.VOUCHER, (2, 0, 0, 0))
    assert names(citizens(db)) == ["Karimova", "Aliyev"]
