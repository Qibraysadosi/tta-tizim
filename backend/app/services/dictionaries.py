"""Course, district, source, operator and institution lookups, loaded from the database once per job."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Course, District, Operator, Organization, Source
from app.models.enums import SourceCode
from app.services.normalize import COURSE_NOISE, DISTRICT_NOISE, DictEntry, DictionaryIndex, normalize_text

# Part of the name of entries such as "Samarqand viloyati (tuman ko'rsatilmagan)".
GENERIC_MARK = "ko'rsatilmagan"


@dataclass(slots=True)
class OperatorIndex:
    """Finds the operator behind a Telegram id, a username or a displayed name."""

    by_telegram_id: dict[int, int] = field(default_factory=dict)
    by_username: dict[str, int] = field(default_factory=dict)
    by_name: dict[str, int] = field(default_factory=dict)
    # Operators whose actions are ignored in every indicator (the owner himself, helper bots).
    not_counted: frozenset[int] = frozenset()

    @classmethod
    def build(cls, operators: Iterable[Operator]) -> OperatorIndex:
        index = cls()
        rows = list(operators)
        for op in rows:
            if op.telegram_id is not None:
                index.by_telegram_id[op.telegram_id] = op.id
            if op.telegram_username:
                index.by_username[clean_username(op.telegram_username)] = op.id
            for name in (op.display_name, *op.aliases):
                key = normalize_text(name)
                if key:
                    index.by_name.setdefault(key, op.id)
        index.not_counted = frozenset(op.id for op in rows if not op.counts_in_reports)
        return index

    def find(
        self, *, telegram_id: int | None = None, username: str | None = None, name: str | None = None
    ) -> int | None:
        """The strongest identifier wins: id, then username, then the displayed name."""
        if telegram_id is not None and telegram_id in self.by_telegram_id:
            return self.by_telegram_id[telegram_id]
        if username and (found := self.by_username.get(clean_username(username))) is not None:
            return found
        return self.by_name.get(normalize_text(name)) if name else None


def clean_username(raw: str) -> str:
    return raw.strip().removeprefix("https://t.me/").removeprefix("@").lower()


@dataclass(slots=True)
class InstitutionIndex:
    """Decides whether an institution named in the voucher system is this training centre."""

    names: frozenset[str]

    @classmethod
    def build(cls, organizations: Iterable[Organization]) -> InstitutionIndex:
        names = (normalize_text(n) for org in organizations for n in (org.name, org.short_name, *org.aliases))
        return cls(frozenset(name for name in names if name))

    def is_ours(self, institution: str | None) -> bool:
        """True when one of our names appears in the text as whole words."""
        text = f" {normalize_text(institution or '')} "
        return any(f" {name} " in text for name in self.names)


@dataclass(frozen=True, slots=True)
class Dictionaries:
    courses: DictionaryIndex
    districts: DictionaryIndex
    sources: dict[SourceCode, int]
    operators: OperatorIndex
    institutions: InstitutionIndex


def spellings(entry: Course | District) -> tuple[str, ...]:
    """Every text that stands for an entry."""
    cyrillic = (entry.name_cyr,) if isinstance(entry, District) and entry.name_cyr else ()
    return (entry.name, *cyrillic, *entry.aliases)


def entries(rows: Sequence[Course] | Sequence[District]) -> Iterator[DictEntry]:
    """What texts are looked up in. Entries that are switched off are recognised, too: old reports must not
    change with the next file. Only a spelling that an active entry has taken over, as when two courses are
    put together, leads to that one."""
    taken = {normalize_text(text) for row in rows if row.is_active for text in spellings(row)}
    for row in rows:
        own = [text for text in spellings(row) if row.is_active or normalize_text(text) not in taken]
        yield DictEntry(row.id, "", tuple(own), is_fallback=GENERIC_MARK in row.name)


def load_dictionaries(db: Session) -> Dictionaries:
    courses = db.scalars(select(Course).order_by(Course.id)).all()
    districts = db.scalars(select(District).order_by(District.id)).all()
    return Dictionaries(
        courses=DictionaryIndex(entries(courses), noise=COURSE_NOISE, strict=True),
        districts=DictionaryIndex(entries(districts), noise=DISTRICT_NOISE),
        sources={SourceCode(row.code): row.id for row in db.scalars(select(Source))},
        operators=OperatorIndex.build(db.scalars(select(Operator).order_by(Operator.id))),
        institutions=InstitutionIndex.build(db.scalars(select(Organization))),
    )
