"""How long the import of 50 000 rows takes into a large database (TZ 4.14). Prints a Markdown table.

    python -m scripts.bench_imports

Run it after `scripts.bench`, on the same database: it adds people to it. The files are complete lists, as the
centre exports them again and again: everybody who is known already and enough new people for 50 000 rows.
After each import all leads are looked up in the voucher list again and the daily figures are rebuilt, so the
time is from the choice of the file until every page shows the new numbers.

The first import of a list takes longer, because every row is new, and attendance has a column per day. Their
times are taken from the imports that have filled the database (`app.cli demo`).
"""

from __future__ import annotations

import random
import sys
import tempfile
import time
from collections.abc import Callable, Iterable, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_sessionmaker, session_scope
from app.models import ImportBatch, Lead, SheetEnrollment, VoucherCitizen, VoucherGroup
from app.models.enums import ImportStatus
from app.services.importers import service

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from sintetik.catalog import COURSES, DISTRICTS  # noqa: E402
from sintetik.people import PeopleFactory, messy_phone, to_cyrillic  # noqa: E402

ROWS = 50_000
LIMIT_S = 60

Rows = Iterable[Sequence[Any]]


def _sheet(db: Session, people: PeopleFactory, rng: random.Random) -> Rows:
    """The "Kursga yozilganlar" table."""
    known = select(SheetEnrollment.raw_name, SheetEnrollment.raw_phone, SheetEnrollment.raw_course)
    rows = [tuple(row) for row in db.execute(known.where(SheetEnrollment.is_active).limit(ROWS))]
    yield "№", "F.I.Sh.", "Telefon raqami", "Tanlagan kursi"
    for number in range(1, ROWS + 1):
        if number <= len(rows):
            yield number, *rows[number - 1]
        else:
            person = people.person()
            yield number, person.official_name, messy_phone(rng, person.phone), rng.choice(COURSES).name


def _vouchers(db: Session, people: PeopleFactory, rng: random.Random) -> Rows:
    """The list of the voucher system with Cyrillic titles."""
    known = (
        select(
            VoucherCitizen.application_no,
            VoucherCitizen.raw_name,
            VoucherCitizen.phones,
            VoucherCitizen.raw_district,
            VoucherCitizen.institution,
            VoucherCitizen.raw_direction,
            VoucherCitizen.raw_status,
            VoucherCitizen.added_on,
            VoucherCitizen.voucher_on,
            VoucherGroup.code,
        )
        .outerjoin(VoucherGroup, VoucherGroup.id == VoucherCitizen.group_id)
        .where(VoucherCitizen.is_active, VoucherCitizen.application_no.is_not(None))
        .limit(ROWS)
    )
    rows = db.execute(known).all()
    last = db.scalar(select(func.max(Lead.received_day))) or date(2026, 12, 1)
    yield (
        "Т/р", "Ариза рақами", "Фуқаронинг Ф.И.Ш.", "Телефон рақами", "Туман (шаҳар)", "Таълим муассасаси",
        "Йўналиш", "Ҳолати", "Тизимга қўшилган сана", "Ваучер берилган сана", "Гуруҳ рақами",
    )  # fmt: skip
    for number in range(1, ROWS + 1):
        if number <= len(rows):
            application, name, phones, *rest = rows[number - 1]
            yield number, application, name, ", ".join(phones), *rest
        else:
            person, added = people.person(), last - timedelta(days=rng.randrange(700))
            yield (
                number,
                f"N-{number:06d}",
                to_cyrillic(person.official_name),
                f"+998{person.phone}",
                DISTRICTS[person.district].cyrillic,
                rows[0].institution if rows else "",
                rng.choice(COURSES).direction,
                rows[0].raw_status if rows else "",
                added,
                added + timedelta(days=9),
                None,
            )


def _write(rows: Rows, path: Path) -> Path:
    book = Workbook(write_only=True)
    table = book.create_sheet("Ro'yxat")
    for row in rows:
        table.append(row)
    book.save(path)
    return path


def _import(path: Path) -> tuple[ImportBatch, float]:
    """Upload, agree with every suggestion of the wizard, import. Seconds without the time a person thinks."""
    start = time.perf_counter()
    sessions = get_sessionmaker()
    with sessions() as db, path.open("rb") as stream:
        batch = service.create_batch(db, stream, path.name).batch
        while batch.status is not ImportStatus.DONE:
            if batch.status is ImportStatus.NEEDS_MAPPING:
                service.submit_mapping(db, batch.id, service.preview(db, batch.id).suggested_answer())
            db.commit()
            service.run_batch(sessions, batch.id)
            db.refresh(batch)
            if batch.status is ImportStatus.FAILED:
                raise SystemExit(f"{path.name}: {batch.summary}")
        return batch, time.perf_counter() - start


def _print_first_imports() -> None:
    print("Birinchi yuklash, hamma qator yangi:\n")
    print("| Fayl | Qator | Soniya | 50 000 qatorga |\n|---|---|---|---|")
    with session_scope() as db:
        done = select(ImportBatch).where(ImportBatch.status == ImportStatus.DONE).order_by(ImportBatch.id)
        for batch in db.scalars(done):
            if batch.finished_at and batch.rows_total:
                seconds = (batch.finished_at - batch.created_at).total_seconds()
                share = seconds * ROWS / batch.rows_total
                print(f"| {batch.file_name} | {batch.rows_total} | {seconds:.0f} | {share:.0f} |")
    print()


def main() -> None:
    files: dict[str, Callable[[Session, PeopleFactory, random.Random], Rows]] = {
        "«Kursga yozilganlar» jadvali": _sheet,
        "Vaucher tizimi ro'yxati": _vouchers,
    }
    rng = random.Random(2026)
    people = PeopleFactory(rng, [district.weight for district in DISTRICTS])
    with session_scope() as db:
        leads = db.scalar(select(func.count()).select_from(Lead)) or 0
    print(f"Bazada {leads:,} lid. Chegara: {LIMIT_S} soniya.\n".replace(",", " "))
    _print_first_imports()
    print("| Fayl | Yangi | O'zgargan | O'zgarmagan | Soniya |\n|---|---|---|---|---|")
    is_slow = False
    with tempfile.TemporaryDirectory() as folder:
        for number, (title, rows) in enumerate(files.items()):
            with session_scope() as db:
                path = _write(rows(db, people, rng), Path(folder) / f"bench-{number}.xlsx")
            batch, seconds = _import(path)
            is_slow = is_slow or seconds > LIMIT_S
            mark = " (sekin)" if seconds > LIMIT_S else ""
            counts = f"{batch.rows_new} | {batch.rows_updated} | {batch.rows_skipped}"
            print(f"| {title}, {ROWS // 1000} 000 qator | {counts} | {seconds:.0f}{mark} |")
    sys.exit(is_slow)


if __name__ == "__main__":
    main()
