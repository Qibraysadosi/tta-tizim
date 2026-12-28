"""The mark that deploy/backup.sh leaves after a backup, and what the home page makes of its age."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from app.core.clock import utc_now
from app.services.backups import MARK, last_backup

REPO = Path(__file__).resolve().parents[2]


def test_no_backup_yet(data_dir: Path) -> None:
    assert last_backup() is None


def test_time_of_the_last_backup(data_dir: Path) -> None:
    made = (utc_now() - timedelta(days=5)).replace(microsecond=0)
    (data_dir / MARK).touch()
    os.utime(data_dir / MARK, (made.timestamp(), made.timestamp()))
    assert last_backup() == made


def test_the_script_leaves_this_very_mark() -> None:
    assert f"/data/{MARK} " in (REPO / "deploy" / "backup.sh").read_text(encoding="utf-8")
