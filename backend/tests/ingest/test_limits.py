"""Requests that are refused as a whole: too large, too many records, or not the expected JSON."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest
from pydantic import BaseModel
from sqlalchemy import String, func, select
from sqlalchemy.orm import Session

from app.api.routes.ingest import MAX_BODY
from app.models import Lead, LeadEvent, LeadPhone
from app.schemas.ingest import MAX_RECORDS, EventRecord, LeadRecord
from app.services import ingest
from tests.ingest.conftest import EVENT, LEAD, Bot, counts


@pytest.fixture
def no_work(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object) -> None:
        raise AssertionError("the request has to be refused before the work begins")

    monkeypatch.setattr(ingest, "_exclusively", refuse)


def many(count: int) -> list[dict[str, Any]]:
    return [LEAD | {"external_id": f"tg:kanal:{i}", "phones": [f"00 {i:07d}"]} for i in range(count)]


def test_as_many_records_as_allowed(bot: Bot, db: Session) -> None:
    assert counts(bot.leads(*many(MAX_RECORDS))) == (MAX_RECORDS, 0, 0)
    assert db.scalar(select(func.count()).select_from(Lead)) == MAX_RECORDS


@pytest.mark.usefixtures("no_work")
def test_too_many_records(bot: Bot) -> None:
    for response in (bot.leads(*many(MAX_RECORDS + 1)), bot.events(*[EVENT] * (MAX_RECORDS + 1))):
        assert response.status_code == 422
        [error] = response.json()["detail"]
        assert (error["type"], error["ctx"]["max_length"]) == ("too_long", MAX_RECORDS)


@pytest.mark.parametrize("path", ["leads", "lead-events"])
@pytest.mark.usefixtures("no_work")
def test_too_large_body(bot: Bot, path: str) -> None:
    def in_pieces() -> Iterator[bytes]:
        yield from [b" " * 1024] * (MAX_BODY // 1024 + 1)

    for body in (b" " * (MAX_BODY + 1), in_pieces()):  # by the declared size, and by counting what arrives
        response = bot.client.post(f"/api/ingest/{path}", content=body, headers=bot.headers)
        assert response.status_code == 413


def test_large_body_within_the_limit(bot: Bot) -> None:
    """The general limit of the application is far smaller."""
    records = [record | {"raw_text": "Ism: Dilnoza\n" + "ш" * 700} for record in many(MAX_RECORDS)]
    assert 800_000 < len(json.dumps({"leads": records})) < MAX_BODY
    assert counts(bot.leads(*records)) == (MAX_RECORDS, 0, 0)


@pytest.mark.parametrize(
    "body", [{}, {"lead": [LEAD]}, {"leads": LEAD}, {"leads": None}, [LEAD], "matn", None]
)
@pytest.mark.usefixtures("no_work")
def test_not_the_expected_object(bot: Bot, body: Any) -> None:
    assert bot.post("leads", body).status_code == 422


@pytest.mark.usefixtures("no_work")
def test_misspelt_list_is_not_ignored(bot: Bot) -> None:
    response = bot.post("leads", {"leads": [], "events": [EVENT]})
    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "events"]]


@pytest.mark.parametrize(
    ("content", "status"),
    [
        (b"", 422),
        (b'{"leads": [', 422),
        (b'{"leads": ["\xff"]}', 400),
        (b"[" * 100_000, 400),
        (b'{"leads": [%s]}' % (b"9" * 5000), 400),
    ],
)
@pytest.mark.usefixtures("no_work")
def test_not_json(bot: Bot, content: bytes, status: int) -> None:
    response = bot.client.post("/api/ingest/leads", content=content, headers=bot.headers)
    assert response.status_code == status


def test_lengths_are_those_of_the_columns() -> None:
    """A longer value would be refused by PostgreSQL, or cut without a word."""

    def longest(model: type[BaseModel], field: str) -> int | None:
        schema = model.model_json_schema()["properties"][field]
        options = [schema, schema.get("items", {}), *schema.get("anyOf", [])]
        options += [option["items"] for option in schema.get("anyOf", []) if "items" in option]
        return next((option["maxLength"] for option in options if "maxLength" in option), None)

    columns: dict[tuple[type[BaseModel], str], Any] = {
        (LeadRecord, "external_id"): Lead.external_id,
        (LeadRecord, "full_name"): Lead.raw_name,
        (LeadRecord, "district"): Lead.raw_district,
        (LeadRecord, "course"): Lead.raw_course,
        (LeadRecord, "phones"): LeadPhone.raw,
        (EventRecord, "lead_external_id"): Lead.external_id,
        (EventRecord, "emoji"): LeadEvent.emoji,
        (EventRecord, "actor"): LeadEvent.raw_actor,
    }
    for (model, field), column in columns.items():
        kind = column.type if isinstance(column.type, String) else getattr(column.type, "impl", None)
        assert longest(model, field) == getattr(kind, "length", None), field
    room_for_a_time = len("@1766376900")
    assert (longest(EventRecord, "external_id") or 0) + room_for_a_time <= LeadEvent.external_id.type.length
