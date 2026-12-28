"""The leads page (TZ 4.8, page 3). Only for looking: nothing here changes a lead."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import CurrentUser, Db, require
from app.api.filters import ReportFilters
from app.core.permissions import Permission
from app.schemas.common import PageQuery, RowId
from app.schemas.leads import LeadDetail, LeadPage, LeadSearch
from app.services import lead_queries, phone_search
from app.services.app_settings import load_settings

Reader = Annotated[CurrentUser, Depends(require(Permission.OWN_VIEW))]

router = APIRouter(prefix="/leads", tags=["leads"])


@router.get("", summary="Leads of a period, newest first")
def list_leads(
    request: Request,
    db: Db,
    user: Reader,
    filters: ReportFilters,
    search: Annotated[LeadSearch, Query()],
    paging: Annotated[PageQuery, Query()],
) -> LeadPage:
    """An operator gets the leads he has worked on.

    Without the permission `phones:view` only a few different phone numbers may be looked for in a short time:
    429 `too_many_searches`.
    """
    full_phones = user.can(Permission.PHONES_VIEW)
    if not full_phones:
        phone_search.check(db, user.row, search.q, request)
    return lead_queries.find_leads(db, filters, search, load_settings(db), paging, full_phones=full_phones)


@router.get("/{lead_id}", summary="One lead with its history")
def show_lead(lead_id: RowId, db: Db, user: Reader) -> LeadDetail:
    """The card itself, every reaction and comment, other applications of the person, the voucher match."""
    return lead_queries.lead_detail(
        db,
        lead_id,
        load_settings(db),
        operator_id=user.operator_scope,
        full_phones=user.can(Permission.PHONES_VIEW),
    )
