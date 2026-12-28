"""Rows that a recalculation must not simply look up again: switched-off entries, answers of the user."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AdSpend, ImportBatch, Lead, LeadPhone, Match, SheetEnrollment, Source
from app.models.enums import (
    CitizenOrigin,
    EventKind,
    ImportKind,
    ImportStatus,
    LeadStatus,
    MatchRule,
    SourceCode,
)
from app.services.recalculate import Change, recompute
from tests.factories import (
    make_ad,
    make_citizen,
    make_course,
    make_district,
    make_event,
    make_group,
    make_lead,
    make_operator,
    make_source,
)

GENERIC = "Samarqand viloyati (tuman ko'rsatilmagan)"
Recompute = Callable[..., None]


@pytest.fixture
def again(db: Session) -> Recompute:
    """`again(Change.COURSES)`: recompute and forget everything loaded before."""
    for code in SourceCode:
        make_source(db, code)

    def run(*changes: Change) -> None:
        db.flush()
        recompute(db, changes or list(Change))
        db.commit()
        db.expire_all()

    return run


def batch(db: Session, kind: ImportKind = ImportKind.TELEGRAM, **values: Any) -> ImportBatch:
    row = ImportBatch(kind=kind, status=ImportStatus.DONE, file_name="fayl", sha256="0" * 64, **values)
    db.add(row)
    db.flush()
    return row


def card(db: Session, text: str, imported: ImportBatch, **values: Any) -> Lead:
    """A lead of an import. Only its text matters: the rest is read from it again."""
    return make_lead(db, "", raw_text=text, import_batch_id=imported.id, **values)


# --- Entries that are switched off ------------------------------------------------------------------------


def test_course_that_is_switched_off_is_still_recognised(db: Session, again: Recompute) -> None:
    """In every table and for new data, too (here: a row without the course): old reports stay as they are,
    whatever is uploaded or computed again."""
    imported, massage = batch(db), make_course(db, "Massaj")
    beauty = make_course(db, "Vizaj", aliases=["makiyaj"], is_active=False)
    text = "Ism: Malika\nTelefon raqami: 00 001 00 00\nkurs: makiyaj, massaj"
    old = card(db, text, imported, course_id=beauty.id, extra_course_ids=[massage.id])
    short = card(db, "Lola, 00 002 00 00, makiyaj", imported, course_id=beauty.id)
    new = card(db, text, imported, course_id=massage.id)
    given = make_lead(db, raw_course="vizaj", course_id=beauty.id)
    row = SheetEnrollment(row_key="1", raw_course="massaj, vizaj", course_id=massage.id)
    row.extra_course_ids = [beauty.id]
    db.add(row)
    group = make_group(db, "G-1", raw_direction="Визаж", course_id=beauty.id)
    student = make_citizen(db, raw_direction="Визаж", course_id=beauty.id, group_id=group.id)
    advert = make_ad(db, date(2026, 12, 1), "5", campaign="Lid | Vizaj | dekabr", course_id=beauty.id)
    again()
    assert (old.course_id, old.extra_course_ids) == (beauty.id, [massage.id])
    assert (short.raw_name, short.raw_course, short.course_id) == ("Lola", "makiyaj", beauty.id)
    assert (new.course_id, new.extra_course_ids) == (beauty.id, [massage.id])
    assert (given.course_id, row.course_id, row.extra_course_ids) == (beauty.id, massage.id, [beauty.id])
    assert (group.course_id, student.course_id, advert.course_id) == (beauty.id,) * 3


def test_old_data_follows_a_spelling_that_was_taken_over(db: Session, again: Recompute) -> None:
    """Two entries are put together: the wrong one is switched off, the right one gets its spellings."""
    imported = batch(db)
    wrong = make_course(db, "Mobilagrafiya", aliases=["mobilograf"], is_active=False)
    right = make_course(db, "Videomontaj", aliases=["mobilagrafiya"])
    moved = card(db, "Ism: Malika\nkurs: Mobilagrafiyaga", imported, course_id=wrong.id)
    stays = card(db, "Ism: Malika\nkurs: mobilograf", imported, course_id=wrong.id)
    citizen = make_citizen(db, raw_direction="Мобилаграфия", course_id=wrong.id)
    again()
    assert (moved.course_id, citizen.course_id) == (right.id, right.id)
    assert stays.course_id == wrong.id  # nobody has claimed this spelling


def test_old_data_keeps_a_district_that_is_switched_off(db: Session, again: Recompute) -> None:
    """Samarqand tumani may be dissolved (docs/LUGATLAR.md). Its people must not become people "from
    somewhere in the region", although the generic entry would recognise the text now."""
    imported = batch(db)
    generic = make_district(db, GENERIC, code="samarqand", aliases=["Samarqand"])
    former = make_district(db, "Samarqand tumani", code="samarqand-t", is_active=False)
    text = "Ism: Malika\nTelefon raqami: 00 001 00 00\ntumani: Samarqand tumani"
    old = card(db, text, imported, district_id=former.id)
    new = card(db, text, imported)
    given = make_lead(db, raw_district="Samarqand tumani", district_id=former.id)
    citizen = make_citizen(db, raw_district="Самарқанд тумани", district_id=former.id)
    again()
    assert (old.district_id, given.district_id, citizen.district_id, new.district_id) == (former.id,) * 4
    assert generic.id != former.id


def test_matches_of_sheet_rows_follow_their_course(db: Session, again: Recompute) -> None:
    """No citizen has changed, only the row: by rule Q3 the course decides who Malika is."""
    course = make_course(db, "Massaj")
    citizen = make_citizen(db, "Собирова Малика", course_id=course.id, voucher_on=date(2026, 9, 1))
    row = SheetEnrollment(row_key="1", raw_name="Malika", raw_course="uqalash")
    db.add(row)
    again()
    assert db.scalars(select(Match.is_found)).all() == [False]
    course.aliases = ["uqalash"]
    again(Change.COURSES)
    match = db.scalars(select(Match)).one()
    assert (match.sheet_enrollment_id, match.citizen_id, match.rule) == (row.id, citizen.id, MatchRule.Q3)


# --- What the user or a bot has said ----------------------------------------------------------------------


def test_ready_made_fields_of_a_bot_are_not_read_from_the_card(db: Session, again: Recompute) -> None:
    massage = make_course(db, "Massaj", aliases=["uqalash"])
    make_course(db, "Vizaj")
    lead = make_lead(
        db,
        "Karimova Dilnoza",
        phones=["+998000010000"],
        raw_text="Ism: Malika\nTelefon raqami: 00 002 00 00\nkurs: vizaj",
        raw_course="uqalash",
        raw_district="Qo'yliq",
        course_id=None,
    )
    unwritten = make_lead(db, course_id=massage.id, district_id=make_district(db).id)
    again()
    assert (lead.raw_name, lead.course_id, lead.district_id) == ("Karimova Dilnoza", massage.id, None)
    assert db.scalars(select(LeadPhone.e164)).all() == ["+998000010000"]
    # Where nothing is written there is nothing to look up.
    assert (unwritten.course_id, unwritten.district_id) == (massage.id, 1)


def test_source_chosen_at_the_upload_stays(db: Session, again: Recompute) -> None:
    """The text looks like the form of the site; without an answer of the user it is taken for one."""
    text = "YANGI ARIZA\nIsmi: Malika\nRaqami: 00 001 00 00"
    guessed, chosen = batch(db), batch(db, options={"source": "other"})
    unknown = card(db, text, guessed, source=SourceCode.OTHER)
    answered = card(db, text, chosen, source=SourceCode.OTHER)
    signed = card(db, text, guessed, source=SourceCode.INSTAGRAM_BOT)  # known from the signature of the post
    again(Change.CARDS)
    codes = {source.id: source.code for source in db.scalars(select(Source))}
    assert [codes[lead.source_id] for lead in (unknown, answered, signed)] == [
        SourceCode.SITE,
        SourceCode.OTHER,
        SourceCode.INSTAGRAM_BOT,
    ]
    assert unknown.import_batch_id == guessed.id  # still the row of that import


def test_file_without_institutions_holds_only_our_citizens(db: Session, again: Recompute) -> None:
    """The user has said so by not choosing a column; an earlier file had named another centre."""
    listed = batch(db, ImportKind.VOUCHER, summary={"all_ours": False})
    all_ours = batch(db, ImportKind.VOUCHER, summary={"all_ours": True})
    citizens = [
        make_citizen(db, institution="Boshqa markaz", is_ours=True, import_batch_id=imported.id)
        for imported in (listed, all_ours)
    ]
    citizens.append(make_citizen(db, institution=None, is_ours=True, import_batch_id=listed.id))
    again(Change.INSTITUTIONS)
    assert [citizen.is_ours for citizen in citizens] == [False, True, True]


def test_group_keeps_the_course_of_its_students(db: Session, again: Recompute) -> None:
    """The first student studies something nobody knows. Students known only from attendance follow their
    group, but only those who had taken the course from it."""
    massage, beauty = make_course(db, "Massaj"), make_course(db, "Vizaj")
    group = make_group(db, "G-1", raw_direction="Дурадгорлик", course_id=beauty.id)
    empty = make_group(db, "G-2", raw_direction="Дурадгорлик", course_id=beauty.id)
    unnamed = make_group(db, "G-3", course_id=beauty.id)
    for direction, course in (("Массаж", massage), ("Визаж", beauty)):
        make_citizen(db, raw_direction=direction, course_id=course.id, group_id=group.id)
    attending = {"raw_direction": "Дурадгорлик", "origin": CitizenOrigin.ATTENDANCE}
    follows = make_citizen(db, group_id=group.id, course_id=beauty.id, **attending)
    unknown = make_citizen(db, group_id=group.id, course_id=None, **attending)
    again(Change.COURSES)
    # Both courses are taught in G-1 as far as the students tell, so there is no reason to change it.
    assert (group.course_id, empty.course_id, unnamed.course_id) == (beauty.id, None, beauty.id)
    assert (follows.course_id, unknown.course_id) == (beauty.id, None)


# --- Events -----------------------------------------------------------------------------------------------


def test_reaction_that_was_taken_off_stays_off(db: Session, again: Recompute) -> None:
    aziza = make_operator(db, "Aziza", telegram_id=7000000001)
    lead = make_lead(db)
    gone = make_event(db, lead, LeadStatus.KELADI, emoji="👍", raw_actor_id="7000000001")
    gone.removed_at = gone.occurred_at
    comment = make_event(db, lead, LeadStatus.KELADI, kind=EventKind.COMMENT, raw_actor="Aziza")
    again(Change.OPERATORS)
    assert (gone.operator_id, comment.operator_id) == (aziza.id, aziza.id)
    assert gone.removed_at is not None
    assert (comment.status_code, lead.current_status) == (None, None)
    assert (lead.events_count, lead.comments_count, lead.responder_id) == (2, 1, aziza.id)


@pytest.mark.parametrize("actor_id", ["0", "9" * 30, "channel7000000001", "٧"])
def test_odd_ids_are_nobody(db: Session, again: Recompute, actor_id: str) -> None:
    make_operator(db, "Aziza", telegram_id=7000000001)
    event = make_event(db, make_lead(db), raw_actor_id=actor_id)
    again(Change.OPERATORS)
    assert event.operator_id is None


# --- Adverts ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("campaign", "ad_set", "course"),
    [
        ("Lid | Massaj | 2026-12", None, "Massaj"),
        ("MASSAJ_22-45", None, "Massaj"),  # the words around it do not matter, unlike in a card
        ("Lid - Massaj - dekabr", None, "Massaj"),
        ("Kasb kurslari", "Vizaj", "Vizaj"),
        ("Lid | Massaj | 2026-12", "Vizaj", "Massaj"),  # the campaign first, as in docs/IMPORT.md
        ("Lid | Massaj | 2026-12", "Toshkent 22-45", "Massaj"),
        ("Massaj, Vizaj", None, None),
        ("Lid yig'ish", "Toshkent", None),
    ],
)
def test_course_of_an_advert(
    db: Session, again: Recompute, campaign: str, ad_set: str | None, course: str | None
) -> None:
    """The rule itself is tested with the importer (tests/importers/test_ads.py); here: it is the same one."""
    names = {make_course(db, name).id: name for name in ("Massaj", "Vizaj")}
    advert = make_ad(db, date(2026, 12, 1), "5", campaign=campaign, ad_set=ad_set)
    again(Change.COURSES)
    assert (advert.course_id and names[advert.course_id]) == course


def test_adverts_follow_the_dictionary(db: Session, again: Recompute) -> None:
    course = make_course(db, "Massaj", aliases=["uqalash"])
    advert = make_ad(db, date(2026, 12, 1), "5.50", campaign="Lid | Uqalash", ad_set="Toshkent")
    again(Change.COURSES)
    assert (advert.course_id, str(advert.spend)) == (course.id, "5.50")
    assert db.scalars(select(AdSpend.id)).all() == [advert.id]


# --- Large tables -----------------------------------------------------------------------------------------


def test_every_portion_is_computed(db: Session, again: Recompute, monkeypatch: pytest.MonkeyPatch) -> None:
    """Rows are read in portions; a course is found in the first, the middle and the last one."""
    monkeypatch.setattr("app.services.recalculate.SQL_CHUNK", 3)
    course, imported = make_course(db, "Massaj"), batch(db)
    text = "Ism: Malika\nTelefon raqami: 00 001 00 00\nkurs: massaj"
    leads = [card(db, text, imported) for _ in range(7)]
    rows = [SheetEnrollment(row_key=str(n), raw_course="massaj") for n in range(7)]
    db.add_all(rows)
    again(Change.COURSES)
    assert [lead.course_id for lead in leads] == [course.id] * 7
    assert [row.course_id for row in rows] == [course.id] * 7
    assert [lead.first_name for lead in leads] == ["Malika"] * 7
