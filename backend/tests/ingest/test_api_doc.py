"""docs/API.md must tell the truth: its tables, limits, codes and examples, and the client that it offers."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.api.routes.ingest import MAX_BODY
from app.models import Lead, LeadEvent
from app.models.enums import LeadStatus, SourceCode, TokenScope
from app.schemas import ingest as schemas
from app.schemas.ingest import EventRecord, IngestResult, LeadRecord
from app.services import ingest
from app.services.app_settings import StatusMapSettings
from app.services.leads_card import AGES
from tests.ingest.conftest import Bot, counts

DOCUMENT = (Path(__file__).resolve().parents[3] / "docs" / "API.md").read_text(encoding="utf-8")


def section(title: str) -> str:
    """The text below a heading, up to the next one of the same level."""
    [part] = [part for part in re.split(r"^## ", DOCUMENT, flags=re.MULTILINE) if part.startswith(title)]
    return part


def code_blocks(language: str, text: str = DOCUMENT) -> list[str]:
    return re.findall(rf"^```{language}\n(.*?)^```", text, flags=re.MULTILINE | re.DOTALL)


def rows(header: str, text: str) -> list[list[str]]:
    """Cells of the table with this header line."""
    [body] = re.findall(rf"^{re.escape(header)}\n\|[-|]+\|\n((?:\|.*\n)+)", text, flags=re.MULTILINE)
    return [[cell.strip() for cell in line.split("|")[1:-1]] for line in body.splitlines()]


# --- Tables -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("title", "model"), [("Lid yuborish", LeadRecord), ("Hodisa yuborish", EventRecord)], ids=str
)
def test_field_tables(title: str, model: type[BaseModel]) -> None:
    table = rows("| Maydon | Turi | Majburiy | Izoh |", section(title))
    fields = {name.strip("`"): (kind, needed) for name, kind, needed, _ in table}
    assert list(fields) == list(model.model_fields)
    properties = model.model_json_schema()["properties"]
    for name, (kind, needed) in fields.items():
        assert (needed == "ha") == model.model_fields[name].is_required(), name
        options = [properties[name], *properties[name].get("anyOf", [])]
        limits = {option[key] for option in options for key in ("maxLength", "maxItems") if key in option}
        assert limits == {int(number) for number in re.findall(r"\d+", kind)}, name


def test_record_codes() -> None:
    documented = {code.strip("`") for code, _ in rows("| Kod | Sababi |", section("Xato kodlari"))}
    source = Path(ingest.__file__).read_text(encoding="utf-8")
    given_by_service = set(re.findall(r'Wrong\(record\.external_id, "(\w+)"', source))
    assert given_by_service == {"empty_lead", "lead_not_found"}
    assert documented == {*schemas._CODES.values(), "invalid"} | given_by_service


def test_request_codes(bot: Bot, monkeypatch: pytest.MonkeyPatch) -> None:
    table = rows("| HTTP | Kod | Sababi | Qayta yuborish |", section("Xato kodlari"))
    documented = {status: set(re.findall(r"`([^`]+)`", code)) for status, code, _, _ in table}
    busy: ApiError = ingest._busy()
    assert documented.pop(str(busy.status)) == {busy.code, "{retry_after_seconds}"}
    assert list(busy.params) == ["retry_after_seconds"]
    bot.headers["Authorization"] = "Bearer x"
    refused = bot.leads()
    assert documented.pop(str(refused.status_code)) == {refused.json()["detail"]["code"]}
    assert documented == {"400": set(), "403": {"scope_missing", "{scope}"}, "413": set(), "422": set()} | {
        "500, 502, 504": set()
    }


def test_limits() -> None:
    table = rows("| Nima | Qancha | Oshib ketsa |", section("So'rov qoidalari"))
    limits = {name: amount for name, amount, _ in table}
    assert MAX_BODY == 1024 * 1024
    assert limits == {
        "Bitta so'rovdagi yozuvlar": f"{schemas.MAX_RECORDS} tagacha",
        "So'rov tanasi": "1 MB gacha",
        "Bir vaqtda navbat kutayotgan so'rovlar": f"{ingest.MAX_WAITING} tagacha",
        "Navbat kutish vaqti": f"{ingest.MAX_WAIT} soniyagacha",
    }
    assert f"{schemas.CLOCK_DRIFT.seconds // 60} daqiqadan ko'proq kelajakdagi" in DOCUMENT
    assert f"{schemas.EARLIEST.year}-yildan oldingi" in DOCUMENT
    assert f"{AGES[0]} dan {AGES[-1]} gacha" in DOCUMENT
    [phones, _] = LeadRecord.model_json_schema()["properties"]["phones"]["anyOf"]
    assert f"har biri {phones['items']['maxLength']} belgigacha" in DOCUMENT


def test_codes_of_sources_scopes_and_reactions() -> None:
    [source] = [
        row
        for row in rows("| Maydon | Turi | Majburiy | Izoh |", section("Lid yuborish"))
        if "source" in row[0]
    ]
    assert set(re.findall(r"`(\w+)`", source[3])) == set(SourceCode)
    assert {scope.strip("`") for scope, _ in re.findall(r"\| (`ingest:\w+`) \| (.+) \|", DOCUMENT)} == set(
        TokenScope
    )
    names = {
        LeadStatus.KOTARMADI: "ko'tarmadi",
        LeadStatus.KELADI: "keladi",
        LeadStatus.RAD_ETDI: "rad etdi",
        LeadStatus.RAQAM_YOQ: "raqam yo'q",
        LeadStatus.OYLAYAPTI: "o'ylayapti",
    }
    [sentence] = re.findall(r"Boshlang'ich jadval: (.+?)\.", DOCUMENT)
    meanings: dict[str, str] = {}
    for part in sentence.split(", "):
        *emojis, name = part.replace(" va ", " ").split(" ", 2 if " va " in part else 1)
        meanings |= dict.fromkeys(emojis, name)
    assert meanings == {emoji: names[status] for emoji, status in StatusMapSettings().reactions.items()}


# --- Examples ---------------------------------------------------------------------------------------------


def test_examples_are_accepted(bot: Bot, db: Session) -> None:
    leads, events, answer = map(json.loads, code_blocks("json"))
    assert counts(bot.post("leads", leads)) == (1, 0, 0)
    assert counts(bot.post("lead-events", events)) == (2, 0, 0)
    [lead] = db.scalars(select(Lead))
    assert (lead.current_status, lead.events_count, lead.comments_count) == (LeadStatus.KELADI, 2, 1)
    assert {event.operator.display_name for event in lead.events if event.operator} == {"Aziza"}
    assert IngestResult.model_validate(answer).model_dump() == answer
    described = rows("| Maydon | Ma'nosi |", section("Javob"))
    assert [name.strip("`") for name, _ in described] == list(answer)


def test_links_inside_the_document() -> None:
    """GitHub makes the anchors: lower case, no punctuation, dashes for blanks."""
    headings = re.findall(r"^## (.+)$", DOCUMENT, flags=re.MULTILINE)
    anchors = [re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings]
    assert re.findall(r"^- \[.+\]\(#(.+)\)$", DOCUMENT, flags=re.MULTILINE) == anchors


# --- The client -------------------------------------------------------------------------------------------


@pytest.fixture
def address(client: TestClient) -> Iterator[str]:
    """The same application behind a real HTTP server."""
    assert isinstance(client.app, FastAPI)
    server = uvicorn.Server(
        uvicorn.Config(client.app, host="127.0.0.1", port=0, lifespan="off", log_level="error")
    )
    thread = threading.Thread(target=server.run)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    thread.join()


def run_client(folder: Path, address: str, token: str) -> subprocess.CompletedProcess[str]:
    """Run the sample as it stands in the document. `-I -S`: only the standard library can be imported."""
    [sample] = code_blocks("python")
    script = folder / "namuna.py"
    script.write_text(sample, encoding="utf-8")
    return subprocess.run(  # noqa: S603
        [sys.executable, "-I", "-S", str(script)],
        env={"PANEL_URL": address, "PANEL_TOKEN": token, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )


def token_of(bot: Bot) -> str:
    return bot.headers["Authorization"].removeprefix("Bearer ")


def test_client_works(bot: Bot, db: Session, address: str, tmp_path: Path) -> None:
    for answer in ("'accepted': 1, 'repeated': 0", "'accepted': 0, 'repeated': 1"):
        result = run_client(tmp_path, address, token_of(bot))
        assert (result.returncode, result.stderr) == (0, "")
        assert result.stdout.splitlines() == [
            f"{{{answer}, 'failed': 0, 'errors': []}}",
            "Keyinroq yuboriladi: 0",
        ]
    db.expire_all()
    [lead] = db.scalars(select(Lead))
    assert (lead.external_id, lead.full_name) == ("tg:1234567890:55", "Karimova Dilnoza")
    assert (lead.source.code, lead.current_status) == (SourceCode.INSTAGRAM_BOT, LeadStatus.KELADI)
    [event] = db.scalars(select(LeadEvent))
    assert event.external_id == "tg:1987654321:301:r:👍:7000000001"
    assert event.operator
    assert event.operator.display_name == "Aziza"


def test_client_comes_back_when_the_panel_is_busy(
    bot: Bot, db: Session, address: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    refusals = iter([True, True, False, True, False])
    original = ingest._wait_for_turn

    def sometimes_busy() -> None:
        if next(refusals):
            raise ingest._busy()
        original()

    monkeypatch.setattr(ingest, "RETRY_AFTER", 0)
    monkeypatch.setattr(ingest, "_wait_for_turn", sometimes_busy)
    result = run_client(tmp_path, address, token_of(bot))
    assert (result.returncode, result.stderr) == (0, "")
    assert next(refusals, None) is None
    assert len(list(db.scalars(select(LeadEvent)))) == 1


def test_client_does_not_insist_when_it_makes_no_sense(bot: Bot, address: str, tmp_path: Path) -> None:
    result = run_client(tmp_path, address, "tta_xato")
    assert result.returncode == 1
    assert result.stderr.endswith("RuntimeError: Panel so'rovni olmadi: HTTP 401\n")


def test_client_keeps_events_for_later(
    bot: Bot, address: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The leads do not arrive, so the event has to wait."""
    monkeypatch.setattr(ingest, "_lead_draft", lambda *_: None)
    result = run_client(tmp_path, address, token_of(bot))
    assert result.returncode == 0
    assert result.stdout.splitlines()[0] == "Lid olinmadi: tg:-1001234567890:55 empty_lead None"
    assert result.stdout.splitlines()[-1] == "Keyinroq yuboriladi: 1"
