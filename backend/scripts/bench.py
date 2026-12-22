"""How long the main pages take with a large database (TZ 4.14). Prints a Markdown table.

Fill an empty database first, for example with two years and 200 000 leads, then measure:

    alembic upgrade head
    python -m app.cli demo --leads 200000 --days 730
    python -m scripts.bench

Every request goes through the whole application inside this process, without a network. A page is as slow as
its slowest request, because the browser sends them all at once.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.security import TokenKind, create_token
from app.db.session import session_scope
from app.main import create_app
from app.models import Lead, User, VoucherGroup
from app.models.enums import Role

LIMIT_MS = 1500


def _pages(last: Lead, group_id: int | None) -> dict[str, list[str]]:
    """Requests of every page; `{period}` is replaced by the days."""
    day = last.received_day
    return {
        "Bosh sahifa": ["/api/overview?{period}"],
        "Lidlar": [
            "/api/leads?{period}",
            "/api/leads?{period}&q=karimov",
            "/api/leads?{period}&neglected=true",
        ],
        "Lid kartochkasi": [f"/api/leads/{last.id}"],
        "Operatorlar": ["/api/operators?{period}", "/api/operators/daily?{period}"],
        "Voronka": ["/api/funnel?{period}", "/api/funnel?{period}&group_by=district"],
        "Vaucher solishtirish": ["/api/matching?{period}", "/api/matching?{period}&subject=sheet"],
        "Guruhlar": ["/api/groups", "/api/groups/exam", f"/api/groups/{group_id}"],
        "Tabel": [f"/api/tabel?year={day.year}&month={day.month}"],
        "Reklama": ["/api/ads?{period}"],
        "Ma'lumot sifati": ["/api/quality?{period}"],
    }


def _measure(client: TestClient, path: str, times: int) -> float:
    """The median in milliseconds."""
    taken = []
    for _ in range(times):
        start = time.perf_counter()
        response = client.get(path)
        taken.append((time.perf_counter() - start) * 1000)
        if response.status_code != 200:
            sys.exit(f"{path}: {response.status_code} {response.text[:200]}")
    return statistics.median(taken)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--times", type=int, default=5, help="how often every request is made")
    times = parser.parse_args().times
    with session_scope() as db:
        leads = db.scalar(select(func.count(Lead.id)))
        last = db.scalar(select(Lead).order_by(Lead.received_at.desc()).limit(1))
        admin = db.scalar(select(User).where(User.role == Role.ADMIN).limit(1))
        group_id = db.scalar(select(func.max(VoucherGroup.id)))
        if last is None or admin is None:
            sys.exit("the database is empty")
        pages = _pages(last, group_id)
        end = last.received_day
        token = create_token(TokenKind.ACCESS, admin.id, admin.token_version)
    client = TestClient(create_app(), headers={"Authorization": f"Bearer {token}"})
    periods = {f"{days} kun": f"from={end - timedelta(days=days - 1)}&to={end}" for days in (30, 365, 730)}
    print(f"{leads} lids, median of {times} requests, ms\n")
    print("| Sahifa | " + " | ".join(periods) + " |")
    print("|---|" + "---|" * len(periods))
    slow = False
    for page, paths in pages.items():
        worst = []
        for period in periods.values():
            taken = {path: _measure(client, path.format(period=period), times) for path in paths}
            slowest = max(taken, key=taken.__getitem__)
            worst.append(taken[slowest])
        slow = slow or worst[0] > LIMIT_MS
        print(f"| {page} | " + " | ".join(f"{ms:.0f}" for ms in worst) + " |")
    sys.exit(1 if slow else 0)


if __name__ == "__main__":
    main()
