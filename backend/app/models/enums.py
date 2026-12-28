"""Closed sets of codes stored in the database. Human-readable Uzbek labels live in the frontend i18n file."""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"
    RAHBAR = "rahbar"
    OPERATOR = "operator"


class SourceCode(StrEnum):
    META_FORM = "meta_form"
    INSTAGRAM_BOT = "instagram_bot"
    SITE = "site"
    MANUAL = "manual"
    OTHER = "other"


class LeadStatus(StrEnum):
    """Result of a call, set by operators as an emoji reaction (see the `status_map` setting)."""

    KOTARMADI = "kotarmadi"
    KELADI = "keladi"
    RAD_ETDI = "rad_etdi"
    RAQAM_YOQ = "raqam_yoq"
    OYLAYAPTI = "oylayapti"


class NameLevel(StrEnum):
    """How complete a person's name is."""

    NONE = "none"
    FIRST_ONLY = "first_only"
    FIRST_LAST = "first_last"
    FULL = "full"


class ParseState(StrEnum):
    """How well a lead card was understood by the parser."""

    OK = "ok"
    PARTIAL = "partial"
    UNRECOGNIZED = "unrecognized"


class EventKind(StrEnum):
    REACTION = "reaction"
    COMMENT = "comment"


class ImportKind(StrEnum):
    TELEGRAM = "telegram"
    SHEET = "sheet"
    VOUCHER = "voucher"
    ATTENDANCE = "attendance"
    ADS = "ads"


class ImportStatus(StrEnum):
    UPLOADED = "uploaded"
    NEEDS_MAPPING = "needs_mapping"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class VoucherStatus(StrEnum):
    """Citizen status in the state voucher system, mapped from free text during import."""

    ARIZA = "ariza"
    BERILGAN = "berilgan"
    OQIYAPTI = "oqiyapti"
    TUGATGAN = "tugatgan"
    RAD_ETILGAN = "rad_etilgan"
    BOSHQA = "boshqa"


class CitizenOrigin(StrEnum):
    """Which file introduced the citizen: the voucher list itself or an attendance sheet seen earlier."""

    VOUCHER = "voucher"
    ATTENDANCE = "attendance"


class MatchRule(StrEnum):
    Q1 = "Q1"
    Q2A = "Q2a"
    Q2B = "Q2b"
    Q3 = "Q3"


class MatchFlag(StrEnum):
    CHECK = "tekshirib_koring"
    MULTIPLE = "bir_nechta_nomzod"
    NO_NAME = "ism_yoq"


class KpiDimension(StrEnum):
    ALL = "all"
    COURSE = "course"
    DISTRICT = "district"
    SOURCE = "source"
    OPERATOR = "operator"


class ReportKind(StrEnum):
    DAILY_PDF = "daily_pdf"
    WEEKLY_XLSX = "weekly_xlsx"
    MONTHLY_XLSX = "monthly_xlsx"
    LEADS_XLSX = "leads_xlsx"
    MATCHING_XLSX = "matching_xlsx"
    TABEL_DOCX = "tabel_docx"


class TokenScope(StrEnum):
    INGEST_LEADS = "ingest:leads"
    INGEST_EVENTS = "ingest:events"
