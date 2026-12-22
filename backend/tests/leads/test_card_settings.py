"""New words and layouts of lead cards come from the settings, without a programmer (TZ 2.1)."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ImportBatch, Lead
from app.models.enums import ImportKind, SourceCode
from app.services.app_settings import load_settings, save_section
from app.services.dictionaries import load_dictionaries
from app.services.importers.base import ImportContext
from app.services.importers.detect import detect
from app.services.importers.registry import get_importer
from app.services.leads_card import CardFormats
from tests.factories import make_course, make_source
from tests.leads.exports import Channel, card, save, save_zip

STRANGE_CARD = "Kim yozdi: Malika Karimova\nBog'lanamiz: 00 111 22 33\nQiziqishi: massaj"


def _import(db: Session, path: Path) -> Lead:
    batch = ImportBatch(kind=ImportKind.TELEGRAM, file_name="a.json", sha256="0")
    db.add(batch)
    db.flush()
    settings, dictionaries = load_settings(db), load_dictionaries(db)
    get_importer(ImportKind.TELEGRAM).run(
        ImportContext(db=db, batch=batch, path=path, dictionaries=dictionaries, settings=settings)
    )
    db.expire_all()
    return db.scalars(select(Lead)).one()


def test_added_words_are_used_by_the_next_import(db: Session, tmp_path: Path) -> None:
    for code in SourceCode:
        make_source(db, code)
    course = make_course(db, "Massaj")
    path = save(tmp_path, Channel().post(1, 0, STRANGE_CARD))
    assert _import(db, path).raw_name != "Malika Karimova"

    words = CardFormats()
    changed = words.model_copy(
        update={"name": (*words.name, "kim yozdi"), "course": (*words.course, "qiziqish")}
    )
    save_section(db, "cards", changed.model_dump(mode="json"))
    db.flush()
    lead = _import(db, path)
    assert (lead.raw_name, lead.course_id) == ("Malika Karimova", course.id)


def test_unknown_fields_are_refused(db: Session) -> None:
    with pytest.raises(ValidationError):
        save_section(db, "cards", {"nickname": ["laqab"]})


def test_zip_and_html_exports_are_recognised(tmp_path: Path) -> None:
    """The HTML one cannot be imported, but its error text explains which format to choose."""
    assert detect(save_zip(tmp_path, [Channel().post(1, 0, card())])) == ImportKind.TELEGRAM
    html = "<!DOCTYPE html><html><head><title>Exported Data</title></head><body></body></html>"
    assert detect(save_zip(tmp_path, {"ChatExport/messages.html": html})) == ImportKind.TELEGRAM
    assert detect(save(tmp_path, {"name": "boshqa JSON"})) is None
