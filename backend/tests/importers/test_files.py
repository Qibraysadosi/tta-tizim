"""Files that are small and would still keep the server busy for hours or fill its memory."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services.importers import files
from app.services.importers.base import ImportFailed
from tests.importers.helpers import HEADER, PEOPLE, csv_file, save, workbook


def test_number_of_sheets_is_limited(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = save(tmp_path, workbook({f"Guruh {number}": (HEADER, *PEOPLE) for number in range(3)}))
    monkeypatch.setattr(files, "MAX_SHEETS", 3)
    with files.open_sheets(path) as sheets:
        assert len(sheets) == 3
    monkeypatch.setattr(files, "MAX_SHEETS", 2)
    with pytest.raises(ImportFailed, match="file_unpacks_too_large"), files.open_sheets(path):
        pass


def test_line_that_does_not_end_is_no_table(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files, "MAX_LINE", 200)
    with files.open_sheets(save(tmp_path, csv_file(HEADER, *PEOPLE))) as [sheet]:
        assert len(list(sheet.open_rows())) == 4
    with (
        files.open_sheets(save(tmp_path, csv_file(HEADER, ("a",) * 200))) as [sheet],
        pytest.raises(ImportFailed, match="file_not_table"),
    ):
        list(sheet.open_rows())
