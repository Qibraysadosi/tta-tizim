"""The list of citizens' applications, exported by hand from the state voucher system (TZ 2.4, 4.9).

One row is one application, so the same person may stand in the list several times. The names of the columns
are not known in advance: the patterns below only prepare the answers of the column wizard.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from functools import cache
from itertools import pairwise
from typing import Any

from sqlalchemy import ColumnElement, Row, delete, exists, func, select, update
from sqlalchemy.orm import Session

from app.core.chunks import chunked
from app.core.clock import local_today
from app.models import Attendance, VoucherCitizen, VoucherGroup
from app.models.enums import CitizenOrigin, ImportKind, VoucherStatus
from app.services.importers.base import ImportContext
from app.services.importers.mapping import (
    FieldSpec,
    MappedTable,
    TabularImporter,
    group_key,
    open_mapped,
    value_code,
)
from app.services.importers.snapshot import (
    FULL_SNAPSHOT,
    History,
    Values,
    close_wrong_groups,
    history,
    leave_out,
    upsert,
)
from app.services.importers.tabular import Record, as_text, parse_date
from app.services.normalize import ParsedName, name_similarity, normalize_text, parse_name, split_phones

# The first code that fits is suggested, so failures and refusals stand before the words they contain:
# "ne zavershil obucheniye", "ariza rad etilgan".
STATUS_CODES: Mapping[str, tuple[str, ...]] = {
    VoucherStatus.BOSHQA: (
        r"chetlash|tashlab|otchisl|(oqish|saf|guruh)\w*dan chiq|muddati|\bsrok",
        r"(tugat|bitir|tamomla|yakunla|yakunlan|kel|ot|ota ol)ma(gan|di)\b",
        r"\bne (zaversh|okonch|proshel|proshl|yavil)",
    ),
    VoucherStatus.RAD_ETILGAN: (r"\brad\b|bekor|otkaz|otklon|annulir|otmen|reject|cancel",),
    VoucherStatus.TUGATGAN: (
        r"(tugat|bitir|tamomla|yakunla|yakunlan)(gan|di)\b|oqish\w* tuga(gan|di)\b",
        r"sertifikat\w* (ol|ber|vidan)|zaversh|okonch|vipusk|finished|completed",
    ),
    VoucherStatus.OQIYAPTI: (
        r"oqimoqda|oqiyap|oqiyot|oqitilmoqda|talim olmoqda|(oqish|oquv|talim)\w* jarayon",
        r"oqish\w* boshlan?(gan|di)\b|obucha[ye]|na obuchenii|prox?odit obuch|studying",
    ),
    VoucherStatus.BERILGAN: (
        r"vaucher\w* (berilgan|berildi|olgan)|^berilgan$|tasdiqlan(gan|di)\b",
        r"\bvidan|odobren|podtverj|approved|issued",
    ),
    VoucherStatus.ARIZA: (
        r"ariza|\byangi\b|korib chiq|kutil|navbat|yuborilgan|^qabul qilin",
        r"zayav|\bnov(iy|aya|oye)\b|rassmotr|ojida|obrabot|pending|\bnew\b",
    ),
}
# An application that the file repeats counts with the state that got furthest.
_STAGES = (
    None,
    VoucherStatus.RAD_ETILGAN,
    VoucherStatus.BOSHQA,
    VoucherStatus.ARIZA,
    VoucherStatus.BERILGAN,
    VoucherStatus.OQIYAPTI,
    VoucherStatus.TUGATGAN,
)

_PERSON = r"(fuqaro|talabgor|arizachi|ariza beruvchi|tinglovchi|oquvchi|talaba|grajdan|zayavitel|slushatel)"
_DAY = r"\b(sana|data|vaqt|kun)"

# A sheet without one of these columns, when it was chosen, is something else than the list.
_LIST_FIELDS = ("name", "direction", "institution", "status")
_NAME_FIELDS = {"name", "last_name", "middle_name"}
MIN_FACTS = 3  # as many empty columns beside a name show that the line is a signature and not an application
# The field behind every column that is not about the name. A file does not erase what it has no column for.
_FIELD_OF = {
    "application_no": "application_no",
    "phones": "phone",
    "raw_district": "district",
    "district_id": "district",
    "institution": "institution",
    "raw_direction": "direction",
    "course_id": "direction",
    "raw_status": "status",
    "status_code": "status",
    "added_on": "added_on",
    "voucher_on": "voucher_on",
    "group_id": "group",
}

MAX_LISTED_TEXTS = 20  # a column with more unknown texts is no status column and may hold names
_PASSPORT = re.compile(r"[a-z]{2} ?\d{7}")


class VoucherImporter(TabularImporter):
    kind = ImportKind.VOUCHER
    fields = (
        FieldSpec(
            "name",
            (
                rf"{_PERSON}.*\bf ?i ?(sh|o)\b|\bf ?i ?(sh|o)\b.*{_PERSON}",
                r"^f ?i ?(sh|o)\b|familiya.*\b(ism|imya)|\b(ism|imya).*familiya",
                r"\bf ?i ?(sh|o)\b",
                rf"^{_PERSON}(ning)?$",
                r"^(?!ota)(\w+ )?(ismi?|imya)$|\bname\b",
            ),
            required=True,
        ),
        FieldSpec("last_name", (r"^(\w+ )?familiya(si)?$",)),
        FieldSpec(
            "middle_name", (r"^(?!.*familiya).*(\bota(si)?(ning)? ism|otchestv)", r"^(\w+ )?sharifi?$")
        ),
        FieldSpec(
            "application_no",
            (
                r"\b(ariza|murojaat|zayav)\w* (malumot\w* )?(raqam|nomer|id\b|kod)"
                r"|\b(nomer|raqam|id) (ariza|zayav)",
                r"^(ariza(si)?|zayavk[ai]|zayavleni\w+)$",
            ),
        ),
        FieldSpec("phone", (r"telefon|\bphone", r"\btel\b|\bmobil", r"\baloqa"), kind="phone"),
        FieldSpec(
            "district",
            (r"^(tuman|rayon)|\byasha\w* (.*\b)?tuman", r"\btuman|\brayon", r"\bhudud|\bshahar|\bgorod"),
        ),
        FieldSpec(
            "institution",
            (
                r"(muas+asa|uchrejden|zaveden)\w*( nomi)?$",
                r"muas+asa|uchrejden|zaveden|\bnt[mu]\b|(oquv|ukuv|talim) markaz|akademiya",
                r"^(?!.*bandlik).*(\bmarkaz|tashkilot|organizats)",
            ),
        ),
        FieldSpec(
            "direction",
            (
                r"y[ou]nalish|napravlen",
                rf"\bkurs(?!.*{_DAY})|mutaxassislik|spetsialnost",
                r"\bkasb(?!.*(markaz|muas+asa))|profess",
            ),
        ),
        FieldSpec(
            "status",
            (
                r"(oqi|oquv|talim)\w* ([hx]olat|status)|status obuch",
                r"^[hx]olat|^status|^sostoyan",
                r"vaucher\w* ([hx]olat|status)|status vaucher",
                r"^(?!.*(oila|ijtimo|bandlik|soglik|semey|sotsial)).*\b([hx]olat|status|sostoyan)",
            ),
            kind="status",
            codes=STATUS_CODES,
        ),
        FieldSpec(
            "added_on",
            (
                rf"(q[ou]shil|kushil|kiritil|yaratil).*{_DAY}|{_DAY}.*(dobavl|sozdan|vnesen)",
                rf"(ariza|murojaat|zayav).*{_DAY}|{_DAY}.*zayav",
                rf"r[ou]yxat.*{_DAY}|{_DAY}.*registr",
                r"^(sana(si)?|data|vaqti?)$",
            ),
            kind="date",
        ),
        FieldSpec(
            "voucher_on",
            (
                rf"vaucher.*beril.*{_DAY}|{_DAY}.*vidachi vaucher",
                rf"^(?!.*(tuga|muddat|amal|srok|okonch|bekor|foydalan))(.*vaucher.*{_DAY}|.*{_DAY}.*vaucher)",
                r"^beril\w* (sana|vaqt)\w*$|^data vidachi$",
            ),
            kind="date",
        ),
        FieldSpec(
            "group", (r"^(?!.*(nogiron|invalid|\bqon|krov|yosh|vozrast|ijtimo|sotsial)).*\b(guru[hx]|grupp)",)
        ),
    )
    marker = (
        r"kasb hunar\w* oqitish vaucher|fuqarolar arizalari|vaucherlar (royxat|reyestr)",
        r"vaucher\w* (beril|raqam|sana|[hx]olat)|vidachi vaucher|nomer vaucher",
        r"tizimga (q[ou]shil|kiritil)",
        r"muas+asa|uchrejden|zaveden|\bnt[mu]\b|(oquv|ukuv) markaz",
        r"\bariza (raqam|sana|[hx]olat)|(nomer|data) (podachi )?zayav",
    )
    options = {FULL_SNAPSHOT: True}

    def run(self, ctx: ImportContext) -> None:
        chosen = frozenset(ctx.mapping.columns if ctx.mapping else ())
        needed = [name for name in _LIST_FIELDS if name in chosen]
        earlier = history(ctx)
        reader = _Reader(ctx, chosen, earlier)
        with open_mapped(ctx, self.fields) as source:
            tables = [table for table in source.tables if table.has(*needed)]
            sheets = [table.name for table in tables]
            skipped = [*source.unreadable, *(t.name for t in source.tables if t.name not in sheets)]
            applications = [application for table in tables for application in reader.read(table)]
        rows, counts = _by_key(applications)
        ctx.report.skipped += counts["repeated_rows"]
        joined = _join_stored(ctx.db, rows, earlier)
        _empty_unread_columns(ctx.db, rows, chosen, earlier)
        _keep_attended_groups(ctx.db, rows)
        # Students known only from attendance never were in the list, so they cannot be gone from it.
        listed = VoucherCitizen.origin == CitizenOrigin.VOUCHER
        attended = _with_lessons(ctx.db, listed, active=True)
        missing = upsert(ctx, VoucherCitizen, rows, within=listed)
        ctx.report.summary |= {
            "sheets": sheets,
            "skipped_sheets": skipped,
            "ours": sum(values["is_ours"] for values in rows.values()),
            "all_ours": "institution" not in chosen,
            **counts,
            **reader.summary(),
            "joined": joined,
            **leave_out(ctx, VoucherCitizen, missing, replaces=listed),
        }
        added = [day for values in rows.values() if (day := values.get("added_on")) and day <= local_today()]
        if added:
            ctx.report.summary["last_day"] = max(added).isoformat()
        # Perhaps only the name of these people was corrected: the result says that their hours stay behind.
        lost = attended & _with_lessons(ctx.db, listed, active=False)
        ctx.report.summary["left_out_with_hours"] = len(lost)
        close_wrong_groups(ctx, reader.groups.added, reader.groups.named)


# --- Reading ----------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Application:
    """One row of the file and the two ways to recognise it in the next file."""

    number: str  # normalised number of the application, empty when the file has none
    identity: str  # who applied for what, where and when
    values: Values


class _Reader:
    """Turns rows of the file into column values and counts what could not be understood."""

    def __init__(self, ctx: ImportContext, chosen: frozenset[str], earlier: History) -> None:
        self._ctx = ctx
        self._chosen = chosen
        self.groups = _Groups(ctx.db, ctx.batch.id, earlier.outdated)
        self._find_course = cache(ctx.dictionaries.courses.find)
        self._find_district = cache(ctx.dictionaries.districts.find)
        self._is_ours = cache(ctx.dictionaries.institutions.is_ours)
        self._counts = Counter[str]()
        self._unknown_statuses = Counter[str]()

    def read(self, table: MappedTable) -> Iterator[_Application]:
        about = self._chosen - _NAME_FIELDS
        if len(about) < MIN_FACTS:
            about = frozenset()  # one empty cell says little: perhaps the person has no phone
        for record in table.records():
            name = _full_name(record)
            if not name.key:
                self._ctx.report.fail(record.row, "no_name", "name", sheet=table.name)
            elif about and not any(_text(record, field) for field in about):
                # Below the list: "Mas'ul xodim: …", "Ro'yxat … tuzildi". An application is about something.
                self._ctx.report.skipped += 1
                self._ctx.report.note(record.row, "only_name", "name", sheet=table.name)
            else:
                yield self._application(record, name, table.name)

    def summary(self) -> dict[str, Any]:
        # A text of one row only may be a name: then another column was taken for the status.
        shared = [text[:100] for text, count in self._unknown_statuses.most_common() if count > 1]
        return {
            "invalid_phones": self._counts["phone"],
            "invalid_dates": self._counts["date"],
            "unknown_courses": self._counts["course"],
            "unknown_districts": self._counts["district"],
            "unknown_statuses": self._unknown_statuses.total(),
            "unknown_status_texts": shared if len(self._unknown_statuses) <= MAX_LISTED_TEXTS else [],
            "new_groups": len(self.groups.added),
        }

    def _application(self, record: Record, name: ParsedName, sheet: str) -> _Application:
        number, institution = _text(record, "application_no"), _text(record, "institution")
        direction, district = _text(record, "direction"), _text(record, "district")
        is_ours = "institution" not in self._chosen or self._is_ours(institution)
        course_id, district_id = self._find_course(direction), self._find_district(district)
        # The dictionaries hold what we teach and where, so only our own rows can show what they lack.
        self._counts["course"] += is_ours and direction is not None and course_id is None
        self._counts["district"] += is_ours and district is not None and district_id is None
        added_on = self._date(record, "added_on", sheet)
        values: Values = {
            "origin": CitizenOrigin.VOUCHER,
            "application_no": number,
            "raw_name": name.raw,
            "full_name": name.full_name,
            "last_name": name.last,
            "first_name": name.first,
            "middle_name": name.middle,
            "name_key": name.key,
            "name_level": name.level,
            "phones": self._phones(record, sheet),
            "raw_district": district,
            "district_id": district_id,
            "institution": institution,
            "is_ours": is_ours,
            "raw_direction": direction,
            "course_id": course_id,
            "raw_status": _text(record, "status"),
            "status_code": self._status(record),
            "added_on": added_on,
            "voucher_on": self._date(record, "voucher_on", sheet),
            "group_id": self.groups.find(_text(record, "group"), direction, course_id) if is_ours else None,
            "is_active": True,
        }
        identity = _digest(
            f"{name.key} {name.middle_key}",
            normalize_text(direction or ""),
            normalize_text(institution or ""),
            str(added_on or ""),
        )
        return _Application(
            number=normalize_text(number or ""),
            identity=identity,
            values={
                name: value for name, value in values.items() if _FIELD_OF.get(name, "name") in self._chosen
            },
        )

    def _status(self, record: Record) -> VoucherStatus | None:
        """The code chosen for the text; a text without an answer is counted and stays without a code."""
        code = value_code(self._ctx.mapping, "status", record.get("status"))
        if code is None and (text := _text(record, "status")):
            self._unknown_statuses[text] += 1
        return VoucherStatus(code) if code else None

    def _phones(self, record: Record, sheet: str) -> list[str]:
        phones = split_phones(record.text("phone"))
        if not all(phone.is_valid for phone in phones):
            self._counts["phone"] += 1
            self._ctx.report.note(record.row, "phone_invalid", "phone", sheet=sheet)
        return [phone.e164 for phone in phones if phone.e164]

    def _date(self, record: Record, field: str, sheet: str) -> date | None:
        cell = record.get(field)
        day = parse_date(cell)
        if day is None and any(char.isdigit() for char in as_text(cell)):
            self._counts["date"] += 1
            self._ctx.report.note(record.row, "date_invalid", field, sheet=sheet)
        return day


def _text(record: Record, field: str) -> str | None:
    """The text of a cell; a dash is how a system prints that there is nothing."""
    text = record.text(field)
    return text if normalize_text(text) else None


def _full_name(record: Record) -> ParsedName:
    """The name from one column or from up to three; a part that the main column has is not repeated."""
    name = record.text("name")
    last, middle = (
        "" if part and f" {normalize_text(part)} " in f" {normalize_text(name)} " else part
        for part in (record.text("last_name"), record.text("middle_name"))
    )
    return parse_name(f"{last} {name} {middle}")


class _Groups:
    """Groups of our own institution by their code: "MAS-01" and «МАС-01» are the same one.

    Codes like «1-guruh» repeat in every institution, so groups of the others must never be asked for here.
    """

    def __init__(self, db: Session, batch_id: int, outdated: Collection[int]) -> None:
        self._db = db
        self._batch_id = batch_id
        groups = db.scalars(select(VoucherGroup).order_by(VoucherGroup.id.desc()))
        self._by_code = {group_key(group.code): group for group in groups}
        # What these are about was told by an earlier reading, perhaps from a wrong column.
        self._doubtful = {group for group in self._by_code.values() if group.import_batch_id in outdated}
        self.added: set[int] = set()
        self.named: set[int] = set()

    def find(self, code: str | None, direction: str | None, course_id: int | None) -> int | None:
        """Id of the group, created when the code is new; None when the text says that there is no group.

        What nobody has said about the group yet is taken from its student.
        """
        code = (code or "")[: VoucherGroup.code.type.length]
        key = group_key(code)
        if not key:
            return None
        group = self._by_code.get(key)
        if group is None:
            group = self._by_code[key] = VoucherGroup(code=code, import_batch_id=self._batch_id)
            self._db.add(group)
            self._db.flush()
            self.added.add(group.id)
        self.named.add(group.id)
        if group in self._doubtful:
            self._doubtful.remove(group)
            group.raw_direction = group.course_id = None
        for name, value in (("raw_direction", direction), ("course_id", course_id)):
            if value is not None and getattr(group, name) is None:
                setattr(group, name, value)
                group.import_batch_id = self._batch_id
        return group.id


# --- Recognising rows -------------------------------------------------------------------------------------


def _digest(*parts: str) -> str:
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def _by_key(applications: Sequence[_Application]) -> tuple[dict[str, Values], dict[str, int]]:
    """Rows by row key; how many were repeated and how many had a number that is no key.

    The number of the application is the key, but only if it really is one. With a column that numbers the
    rows of the file, or a number that several applications share, the next file would put the data of one
    person on another. Such numbers are not even stored: attendance sheets are matched by them too. Neither
    are passport numbers, whatever column was chosen.
    """
    owners: defaultdict[str, set[str]] = defaultdict(set)
    for application in applications:
        owners[application.number].add(application.identity)
    is_numbering = _is_numbering([application.number for application in applications])
    rows: dict[str, Values] = {}
    repeated = unused = 0
    for application in applications:
        number, key, values = application.number, application.identity, application.values
        if number and not is_numbering and len(owners[number]) == 1 and not _PASSPORT.fullmatch(number):
            key = _digest("application", number)
        elif number:
            values["application_no"] = None
            unused += 1
        repeated += key in rows
        if key not in rows or _stage(values) > _stage(rows[key]):
            rows[key] = values
    return rows, {"repeated_rows": repeated, "unused_numbers": unused}


def _is_numbering(numbers: Sequence[str]) -> bool:
    """True for 1, 2, 3 …: small numbers, most of which follow the one above."""
    counts = [int(number) if number.isdecimal() and len(number) < 8 else 0 for number in numbers]
    neighbours = sum(abs(a - b) == 1 for a, b in pairwise(counts))
    smallest = min(filter(None, counts), default=None)
    return smallest is not None and smallest <= len(counts) and neighbours * 2 >= len(counts) - 1


def _stage(values: Values) -> int:
    return _STAGES.index(values.get("status_code"))


_FACTS = ("application_no", "added_on", "course_id", "group_id")
UNSURE, SAME_FILE, SAME_PERSON, SAME_GROUP = range(4)


def _join_stored(db: Session, rows: Mapping[str, Values], earlier: History) -> int:
    """Recognise our citizens who are stored under another key than the file gives them.

    These are students whom an attendance sheet named before the list did, and everybody once the file gets
    a column with application numbers, or once a wrong column has been corrected. Attendance belongs to the
    stored row, so a second one would show an absent student. In doubt nothing is joined: two rows must fit
    each other and nobody else.
    """
    names = ("id", "row_key", "is_ours", "name_key", "raw_name", "origin", "import_batch_id", *_FACTS)
    columns = {name: getattr(VoucherCitizen, name) for name in names}
    # The course of a group may have become known after its students were added.
    columns["course_id"] = func.coalesce(VoucherCitizen.course_id, VoucherGroup.course_id).label("course_id")
    query = select(*columns.values()).outerjoin(VoucherGroup, VoucherGroup.id == VoucherCitizen.group_id)
    stored = {row.row_key: row for row in db.execute(query)}
    listed: defaultdict[str, list[str]] = defaultdict(list)
    for key, values in rows.items():
        if values["is_ours"]:
            listed[values["name_key"]].append(key)
    pairs = [
        (row.id, key, _likeness(row, rows[key], is_same_file=row.id in earlier.met))
        for row in stored.values()
        if row.is_ours and row.row_key not in rows
        for key in listed.get(row.name_key, ())
    ]
    joined: dict[str, int] = {}
    # What only a wrong column of this file has brought comes last: perhaps another file knows the person.
    known = [pair for pair in pairs if pair[0] not in earlier.only_here]
    steps = [(known, SAME_GROUP), (known, SAME_PERSON)] if len(known) < len(pairs) else []
    for among, level in (*steps, (pairs, SAME_GROUP), (pairs, SAME_PERSON), (pairs, SAME_FILE)):
        taken = set(joined.values())
        fitting = [
            (citizen_id, key)
            for citizen_id, key, likeness in among
            if likeness >= level and citizen_id not in taken and key not in joined
        ]
        ids, keys = Counter(citizen_id for citizen_id, _key in fitting), Counter(key for _id, key in fitting)
        joined |= {key: citizen_id for citizen_id, key in fitting if ids[citizen_id] == keys[key] == 1}
    by_id = {row.id: row for row in stored.values()}
    doubles = []
    for key, citizen_id in joined.items():
        person, listed_as = by_id[citizen_id], stored.get(key)
        if listed_as is None:
            continue
        if person.origin == CitizenOrigin.ATTENDANCE:
            doubles.append((person, listed_as.id))
        elif listed_as.id in earlier.only_here:
            doubles.append((listed_as, citizen_id))
        elif listed_as.name_key != rows[key]["name_key"]:
            # The number was right and the name wrong until now: nobody has recognised who it was.
            doubles.append((person, listed_as.id))
    merged = _merge(db, doubles)
    changes = [
        {"id": citizen_id, "row_key": key}
        for key, citizen_id in joined.items()
        if key not in stored or stored[key].id in merged
    ]
    for chunk in chunked(changes):
        db.execute(update(VoucherCitizen), chunk)
    return len(changes) + sum(citizen_id in merged for citizen_id in joined.values())


def _merge(db: Session, doubles: Sequence[tuple[Row[Any], int]]) -> set[int]:
    """People who once got a second row because the first one did not show who they are. Returns the rows that
    are gone.

    Their lessons go to the other row. If both have lessons in one group, they are two people.
    """
    if not doubles:
        return set()
    groups: defaultdict[int, set[int]] = defaultdict(set)
    for citizen_id, group_id in db.execute(select(Attendance.citizen_id, Attendance.group_id).distinct()):
        groups[citizen_id].add(group_id)
    merged = [(row, id_) for row, id_ in doubles if groups[row.id].isdisjoint(groups[id_])]
    for row, id_ in merged:
        db.execute(update(Attendance).where(Attendance.citizen_id == row.id).values(citizen_id=id_))
        without_group = VoucherCitizen.id == id_, VoucherCitizen.group_id.is_(None)
        db.execute(update(VoucherCitizen).where(*without_group).values(group_id=row.group_id))
        db.execute(delete(VoucherCitizen).where(VoucherCitizen.id == row.id))
    return {row.id for row, _ in merged}


def _likeness(row: Row[Any], values: Values, *, is_same_file: bool) -> int:
    """How sure it is that two rows with an equal name key are about one application.

    Nothing that both rows know may differ, and the name alone is no proof: the group, the father, the day or
    the course must be the same as well. The course proves little when the groups are different.

    `is_same_file`: an earlier reading of this very file has had the stored row. Then the file has the person
    for certain, and a number, a day or a course that differs now came from another column.
    """
    old, new = parse_name(row.raw_name), parse_name(values["raw_name"])
    facts = {name: (getattr(row, name), values.get(name)) for name in _FACTS}
    same = {name: a == b for name, (a, b) in facts.items() if a is not None and b is not None}
    in_doubt = SAME_FILE if is_same_file else UNSURE
    if name_similarity(old, new) < 1 or not (same.get("application_no", True) or is_same_file):
        return UNSURE
    if same.get("application_no") or same.get("group_id"):
        return SAME_GROUP  # also when the day of the application has been corrected
    if not same.get("added_on", True):
        return in_doubt
    same_father = bool(old.middle_key and new.middle_key)
    same_course = same.get("course_id", False) and "group_id" not in same
    is_proven = same_father or same.get("added_on", False) or same_course
    return SAME_PERSON if is_proven and same.get("course_id", True) else in_doubt


def _empty_unread_columns(
    db: Session, rows: Mapping[str, Values], chosen: Collection[str], earlier: History
) -> None:
    """A file does not erase what it has no column for, unless the file itself has brought it.

    When nobody else has ever said anything about a row, all of it came from this file, some of it perhaps
    through a column that was chosen by mistake and is not chosen any more.
    """
    empty: Values = {name: None for name, field in _FIELD_OF.items() if field not in chosen}
    if "phones" in empty:
        empty["phones"] = []
    from_this_file = VoucherCitizen.import_batch_id.in_(earlier.readings)
    for ids in chunked(earlier.only_here if empty else ()):
        for key in db.scalars(
            select(VoucherCitizen.row_key).where(VoucherCitizen.id.in_(ids), from_this_file)
        ):
            if key in rows:
                rows[key].update(empty)


def _with_lessons(db: Session, listed: ColumnElement[bool], *, active: bool) -> set[int]:
    """People of the list who have attended lessons, among those who count or among the others."""
    attended = exists().where(Attendance.citizen_id == VoucherCitizen.id)
    query = select(VoucherCitizen.id).where(listed, VoucherCitizen.is_active.is_(active), attended)
    return set(db.scalars(query))


def _keep_attended_groups(db: Session, rows: Mapping[str, Values]) -> None:
    """An empty cell takes nobody out of the group whose lessons they attended."""
    attended = exists().where(
        Attendance.citizen_id == VoucherCitizen.id, Attendance.group_id == VoucherCitizen.group_id
    )
    for key, group_id in db.execute(select(VoucherCitizen.row_key, VoucherCitizen.group_id).where(attended)):
        values = rows.get(key)
        if values and values["is_ours"] and values.get("group_id", group_id) is None:
            values["group_id"] = group_id
