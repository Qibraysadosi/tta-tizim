"""Write the small sample files of `namunalar/` anew: `python -m sintetik` in the root of the repository."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from sintetik.files import write_all
from sintetik.world import WorldConfig, build_world

FOLDER = Path(__file__).parent / "namunalar"
SAMPLE = WorldConfig(end=date(2026, 12, 20), days=60, leads=120, citizens=60, groups=4, has_mistakes=True)

if __name__ == "__main__":
    for path in write_all(build_world(SAMPLE), FOLDER):
        print(f"{path.relative_to(FOLDER.parent.parent)}: {path.stat().st_size // 1024 + 1} KB")
