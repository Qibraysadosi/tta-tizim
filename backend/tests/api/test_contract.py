"""What holds for all pages: a complete description for the frontend, a fixed number of queries."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session

from app.models.enums import LeadStatus
from tests.api.conftest import Panel
from tests.api.world import World, refresh
from tests.factories import make_citizen, make_event, make_lead, make_operator, phone, tashkent

FILTERS = {"from", "to", "course_id", "district_id", "source_id", "operator_id"}
PAGING = {"page", "page_size"}
PARAMETERS = {
    "/api/ads": FILTERS | {"by_ad_set"},
    "/api/funnel": FILTERS | {"group_by"},
    "/api/groups": PAGING | {"course_id", "progress"},
    "/api/groups/exam": PAGING | {"course_id", "mark", "all_groups"},
    "/api/groups/{group_id}": {"group_id"},
    "/api/leads": FILTERS
    | PAGING
    | {"status", "q", "by", "neglected", "duplicates", "in_voucher", "unrecognized"},
    "/api/leads/{lead_id}": {"lead_id"},
    "/api/matching": FILTERS | PAGING | {"subject", "result", "rule", "q"},
    "/api/meta": set(),
    "/api/operators": FILTERS,
    "/api/operators/daily": FILTERS,
    "/api/overview": FILTERS,
    "/api/quality": FILTERS,
    "/api/tabel": {"year", "month", "district_id"},
}


@pytest.fixture
def schema(client: TestClient) -> dict[str, Any]:
    description: dict[str, Any] = client.get("/api/openapi.json").json()
    return description


@pytest.mark.parametrize("path", PARAMETERS)
def test_endpoint_is_described(schema: dict[str, Any], path: str) -> None:
    """The frontend generates its types from this schema."""
    methods = schema["paths"][path]
    assert list(methods) == ["get"]  # the pages only look
    operation = methods["get"]
    assert operation["summary"]
    assert len(operation["tags"]) == 1
    assert {parameter["name"] for parameter in operation.get("parameters", [])} == PARAMETERS[path]
    answer = operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert answer["$ref"].startswith("#/components/schemas/")


def test_answers_have_no_optional_fields(schema: dict[str, Any]) -> None:
    """A field is always there, null when there is nothing to say: the generated types need no "undefined"."""
    schemas = schema["components"]["schemas"]
    seen: set[str] = set()

    def visit(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                visit(item)
        elif isinstance(node, dict):
            name = str(node.get("$ref", "")).rpartition("/")[2]
            if name and name not in seen:
                seen.add(name)
                assert set(schemas[name].get("required", [])) == set(schemas[name].get("properties", [])), (
                    name
                )
                visit(schemas[name])
            for value in node.values():
                visit(value)

    for path in PARAMETERS:
        visit(schema["paths"][path]["get"]["responses"]["200"])
    assert {"LeadRow", "MatchOut", "Overview", "StudentRow", "Campaign"} <= seen


@contextmanager
def _counting(engine: Engine) -> Iterator[list[str]]:
    statements: list[str] = []

    def remember(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", remember)
    yield statements
    event.remove(engine, "before_cursor_execute", remember)


@pytest.mark.parametrize(
    "path",
    ["/leads", "/leads/{dilnoza}", "/matching", "/operators", "/operators/daily", "/funnel?group_by=course"],
)
def test_more_rows_do_not_need_more_queries(
    db: Session, engine: Engine, rahbar: Panel, world: World, path: str
) -> None:
    path = path.format(**world._asdict())
    with _counting(engine) as before:
        rahbar.get(path)
    for number in range(20):
        lead = make_lead(
            db,
            f"Aliyev Vali{number}",
            received_at=tashkent("2026-12-20", "10:00"),
            phones=[phone(1), phone(100 + number)],
            course_id=world.massaj,
            district_id=world.chilonzor,
        )
        make_event(db, lead, LeadStatus.KELADI, operator=make_operator(db, f"Operator {number}"))
        make_citizen(db, f"Aliyev Vali{number}", phones=[phone(100 + number)])
    refresh(db)
    with _counting(engine) as after:
        rahbar.get(path)
    assert before
    assert len(after) == len(before)
