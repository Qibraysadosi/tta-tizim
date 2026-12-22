"""All ORM models; importing this package registers every table on `Base.metadata`."""

from app.models.analytics import AdSpend, KpiDaily, Match
from app.models.dictionaries import Course, District, Source
from app.models.imports import ImportBatch, ImportMapping
from app.models.leads import Lead, LeadEvent, LeadPhone
from app.models.people import Operator, Organization, User
from app.models.system import ApiToken, AuditLog, ReportFile, Setting
from app.models.vouchers import Attendance, SheetEnrollment, VoucherCitizen, VoucherGroup

__all__ = [
    "AdSpend",
    "ApiToken",
    "Attendance",
    "AuditLog",
    "Course",
    "District",
    "ImportBatch",
    "ImportMapping",
    "KpiDaily",
    "Lead",
    "LeadEvent",
    "LeadPhone",
    "Match",
    "Operator",
    "Organization",
    "ReportFile",
    "Setting",
    "SheetEnrollment",
    "Source",
    "User",
    "VoucherCitizen",
    "VoucherGroup",
]
