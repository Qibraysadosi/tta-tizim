"""Colours of the documents: the light theme of the panel (frontend/src/styles/tokens.css), as RRGGBB."""

from __future__ import annotations

from app.models.enums import LeadStatus

SUNKEN = "F3F7F8"
RULE = "CFDDE1"
INK, INK_2, INK_3 = "0F2931", "3B545D", "516972"
ACCENT, ACCENT_SOFT, ON_ACCENT = "036279", "DDF1F6", "FFFFFF"
SUCCESS = "03663E"
WARN, WARN_SOFT = "7A5103", "FBEDCD"
DANGER = "AC281B"
SERIES = "00A2C7"  # a chart series that is not a status

STATUS_MARKS: dict[LeadStatus | None, str] = {
    LeadStatus.KELADI: "00764F",
    LeadStatus.OYLAYAPTI: "B58C00",
    LeadStatus.KOTARMADI: "5E7DC8",
    LeadStatus.RAD_ETDI: "C52F15",
    LeadStatus.RAQAM_YOQ: "6F3A78",
    None: "B4C0C3",
}
