"""The page "Tabel": what the Word file will contain (TZ 4.8, page 8)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import Db, require
from app.core.permissions import Permission
from app.schemas.tabel import Signers, Tabel, TabelDay, TabelRow, TabelSearch
from app.services.app_settings import load_settings
from app.services.lead_queries import district_names
from app.services.metrics.tabel import month_table

router = APIRouter(prefix="/tabel", tags=["tabel"], dependencies=[Depends(require(Permission.ALL_VIEW))])


@router.get("", summary="Attendance of a month by students and days")
def show_tabel(db: Db, search: Annotated[TabelSearch, Query()]) -> Tabel:
    """Students of all courses together, as one sheet for the chosen districts."""
    table = month_table(db, search.year, search.month, search.district_id)
    names = district_names(db)
    return Tabel(
        year=table.year,
        month=table.month,
        districts=[names[i] for i in search.district_id if i in names],
        days=[TabelDay.model_validate(day) for day in table.days],
        rows=[
            TabelRow(
                id=row.citizen_id,
                full_name=row.full_name,
                hours=[None if hours is None else float(hours) for hours in row.hours],
                total=float(row.total),
            )
            for row in table.rows
        ],
        signers=Signers.model_validate(load_settings(db).tabel),
    )
