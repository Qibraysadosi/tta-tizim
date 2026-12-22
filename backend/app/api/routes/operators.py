"""The operators page (TZ 4.8, page 4). An operator gets only his own row and days."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import Db, require
from app.api.filters import ReportFilters
from app.core.permissions import Permission
from app.schemas.indicators import Period
from app.schemas.operators import OperatorRow, OperatorsDaily, OperatorTable, Work, WorkDay
from app.services.app_settings import load_settings
from app.services.lead_queries import operator_names, operator_series
from app.services.metrics.operators import operator_days, operator_table

router = APIRouter(
    prefix="/operators", tags=["operators"], dependencies=[Depends(require(Permission.OWN_VIEW))]
)


@router.get("", summary="Work of every operator")
def show_operators(db: Db, filters: ReportFilters) -> OperatorTable:
    """The period is about the day of the work, not about the day the lead arrived."""
    table, names = operator_table(db, filters, load_settings(db)), operator_names(db)
    return OperatorTable(
        period=Period.of(filters),
        rows=[
            OperatorRow(operator=names.get(row.operator_id), work=Work.model_validate(row.work))
            for row in table.rows
        ],
        total=Work.model_validate(table.total) if table.total else None,
    )


@router.get("/daily", summary="Work day by day")
def show_operator_days(db: Db, filters: ReportFilters) -> OperatorsDaily:
    """For the chart: the chosen operators together, and each of them apart."""
    settings = load_settings(db)
    return OperatorsDaily(
        period=Period.of(filters),
        total=[WorkDay.model_validate(day) for day in operator_days(db, filters, settings)],
        operators=operator_series(db, filters, settings),
    )
