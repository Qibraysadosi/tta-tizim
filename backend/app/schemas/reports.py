"""Orders for documents and the list of the ones made so far (TZ 4.8 page 10, 4.10)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.api.filters import FilterQuery
from app.models.enums import ReportKind
from app.schemas.common import Day
from app.schemas.indicators import Result
from app.schemas.leads import LeadSearch
from app.schemas.matching import MatchSearch
from app.schemas.tabel import TabelSearch

# A misspelt filter must not end in a report about something else.
_STRICT = ConfigDict(extra="forbid")


class DailyReportIn(BaseModel):
    """One day on one page, for the phone (PDF)."""

    model_config = _STRICT

    kind: Literal[ReportKind.DAILY_PDF]
    day: Day


class PeriodReportIn(FilterQuery):
    """A week or a month with all its tables (Excel). Days after today are left out."""

    model_config = _STRICT

    kind: Literal[ReportKind.WEEKLY_XLSX, ReportKind.MONTHLY_XLSX]
    first: Day = Field(alias="from")
    last: Day = Field(alias="to", description="Included; a week has at most 7 days, a month at most 31")


class LeadsReportIn(FilterQuery, LeadSearch):
    """The whole list "Lidlar" (Excel). The fields are those of GET /api/leads."""

    model_config = _STRICT

    kind: Literal[ReportKind.LEADS_XLSX]


class MatchingReportIn(FilterQuery, MatchSearch):
    """The whole table "Vaucher solishtirish" (Excel). The fields are those of GET /api/matching."""

    model_config = _STRICT

    kind: Literal[ReportKind.MATCHING_XLSX]


class TabelReportIn(TabelSearch):
    """The attendance sheet of a month (Word). The fields are those of GET /api/tabel."""

    model_config = _STRICT

    kind: Literal[ReportKind.TABEL_DOCX]


ReportIn = Annotated[
    DailyReportIn | PeriodReportIn | LeadsReportIn | MatchingReportIn | TabelReportIn,
    Field(discriminator="kind"),
]


class ReportLink(BaseModel):
    """A way to a document that needs no sign-in, for a few minutes."""

    path: str = Field(description="Address of the file on this server, with the signature in it")
    expires_in: int = Field(description="Seconds until the link stops working")


class ReportAuthor(Result):
    id: int
    full_name: str


class ReportOut(Result):
    """One line of the report history."""

    id: int
    kind: ReportKind
    file_name: str
    file_size: int
    first_day: date | None = Field(validation_alias="period_start")
    last_day: date | None = Field(validation_alias="period_end")
    params: Annotated[dict[str, Any], AfterValidator(lambda params: params.get("order", {}))] = Field(
        description="The order itself, without its kind"
    )
    created_at: datetime
    created_by: ReportAuthor | None
