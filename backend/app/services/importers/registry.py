"""Which importer reads which kind of file. A new importer is one more line in `_ALL`."""

from __future__ import annotations

from app.models.enums import ImportKind
from app.services.importers.ads import AdsImporter
from app.services.importers.attendance import AttendanceImporter
from app.services.importers.base import Importer, ImportFailed
from app.services.importers.mapping import TabularImporter
from app.services.importers.sheet import SheetImporter
from app.services.importers.telegram_export import TelegramImporter
from app.services.importers.voucher import VoucherImporter

_ALL: tuple[Importer, ...] = (
    SheetImporter(),
    TelegramImporter(),
    VoucherImporter(),
    AttendanceImporter(),
    AdsImporter(),
)

IMPORTERS: dict[ImportKind, Importer] = {importer.kind: importer for importer in _ALL}


def get_importer(kind: ImportKind) -> Importer:
    importer = IMPORTERS.get(kind)
    if importer is None:
        raise ImportFailed("kind_not_supported", kind=kind)
    return importer


def tabular_importers() -> list[TabularImporter]:
    return [importer for importer in IMPORTERS.values() if isinstance(importer, TabularImporter)]
