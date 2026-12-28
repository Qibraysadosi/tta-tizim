"""Are backups still being made? `deploy/backup.sh` touches a file in the data folder after every success.

A backup that has stopped tells nobody: the cron job of the server writes into a log that nobody reads. So the
home page looks at the age of that file.
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.core.config import get_settings

MARK = "oxirgi-nusxa"


def last_backup() -> datetime | None:
    """When the last backup was made; None when there has never been one."""
    try:
        return datetime.fromtimestamp((get_settings().data_dir / MARK).stat().st_mtime, UTC)
    except FileNotFoundError:
        return None
