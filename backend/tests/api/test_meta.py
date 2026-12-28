"""Options of the filters and the age of the data."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.seed import ensure_defaults
from app.models import ImportBatch, Organization
from app.models.enums import ImportKind, ImportStatus, SourceCode
from tests.api.conftest import Panel
from tests.api.world import World
from tests.factories import (
    make_course,
    make_district,
    make_lead,
    make_operator,
    make_source,
    tashkent,
)


def test_empty_installation(rahbar: Panel) -> None:
    meta = rahbar.get("/meta")
    assert meta["freshness"] == [
        {
            "kind": kind,
            "last_import_at": None,
            "data_until": None,
            "as_of": None,
            "is_stale": True,
            "limit_days": days,
        }
        for kind, days in (("telegram", 2), ("sheet", 7), ("voucher", 7), ("attendance", 7), ("ads", 3))
    ]
    assert {name: value for name, value in meta.items() if name != "freshness"} == {
        "organization": None,
        "courses": [],
        "districts": [],
        "sources": [],
        "operators": [],
        "first_day": None,
        "last_day": None,
        "has_work": False,
    }


def test_options_in_their_usual_order(db: Session, rahbar: Panel) -> None:
    db.add(Organization(name="Toshkent ta'lim akademiyasi", short_name="TTA"))
    last = make_course(db, "Buxgalteriya", sort_order=2)
    smm, massaj = (
        make_course(db, "SMM", sort_order=1),
        make_course(db, "Massaj", sort_order=1, is_active=False),
    )
    far = make_district(db, "Chilonzor", sort_order=2)
    near = make_district(db, "Qibray", sort_order=1, region="Toshkent viloyati")
    site, meta_form = make_source(db, SourceCode.SITE), make_source(db)
    site.sort_order = 3
    malika, aziza = make_operator(db, "Malika"), make_operator(db, "Aziza", is_active=False)
    make_operator(db, "Yordamchi bot", counts_in_reports=False)
    db.add(
        ImportBatch(
            kind=ImportKind.TELEGRAM,
            status=ImportStatus.DONE,
            file_name="a.json",
            sha256="0",
            finished_at=tashkent("2026-12-21", "10:00"),
        )
    )
    db.commit()

    meta = rahbar.get("/meta")
    assert meta["organization"] == {"name": "Toshkent ta'lim akademiyasi", "short_name": "TTA"}
    assert meta["courses"] == [
        {"id": massaj.id, "name": "Massaj", "is_active": False},
        {"id": smm.id, "name": "SMM", "is_active": True},
        {"id": last.id, "name": "Buxgalteriya", "is_active": True},
    ]
    assert meta["districts"] == [
        {"id": near.id, "name": "Qibray", "region": "Toshkent viloyati", "is_active": True},
        {"id": far.id, "name": "Chilonzor", "region": "Toshkent shahri", "is_active": True},
    ]
    assert meta["sources"] == [{"id": meta_form.id, "name": "meta_form"}, {"id": site.id, "name": "site"}]
    assert meta["operators"] == [
        {"id": aziza.id, "name": "Aziza", "is_active": False},  # her old work can still be looked at
        {"id": malika.id, "name": "Malika", "is_active": True},
    ]
    assert meta["freshness"][0] == {
        "kind": "telegram",
        "last_import_at": "2026-12-21T05:00:00Z",
        "data_until": None,  # an import from before that was noted
        "as_of": "2026-12-21",
        "is_stale": False,
        "limit_days": 2,
    }


def test_days_with_leads(rahbar: Panel, world: World) -> None:
    meta = rahbar.get("/meta")
    assert (meta["first_day"], meta["last_day"]) == ("2026-11-10", "2026-12-22")
    assert meta["has_work"] is True


def test_leads_without_the_work_of_the_operators(db: Session, rahbar: Panel) -> None:
    """The channel is loaded, its discussion group is not."""
    make_lead(db)
    db.commit()
    meta = rahbar.get("/meta")
    assert (meta["first_day"], meta["has_work"]) == ("2026-12-22", False)


def test_operator_sees_only_himself(aziza: Panel, world: World) -> None:
    meta = aziza.get("/meta")
    assert meta["operators"] == [{"id": world.aziza, "name": "Aziza", "is_active": True}]
    assert len(meta["courses"]) == len(meta["districts"]) == 2


def test_starting_dictionaries(db: Session, rahbar: Panel) -> None:
    ensure_defaults(db)
    db.commit()
    meta = rahbar.get("/meta")
    assert meta["organization"]["short_name"] == "TTA"
    assert [len(meta[name]) for name in ("courses", "districts", "sources")] == [9, 220, 5]
    assert meta["districts"][0]["region"] == "Toshkent shahri"
