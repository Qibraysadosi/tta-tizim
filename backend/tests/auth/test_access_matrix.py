"""Which role can use which endpoint (TZ 4.11, 5.2: "har rol har bir yo'lga kira oladimi-yo'qmi").

ADDING AN ENDPOINT: put one line into EXPECTED, sorted by path. Without it `test_table_is_complete` fails.
"""

from __future__ import annotations

import re
from typing import Literal

import pytest
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import TokenKind, create_token
from app.models.enums import Role
from tests.auth.conftest import AddUser
from tests.auth.helpers import bearer

ADMIN = {Role.ADMIN}
MANAGERS = {Role.ADMIN, Role.RAHBAR}  # everybody who sees all operators
EVERYONE = {Role.ADMIN, Role.RAHBAR, Role.OPERATOR}
BOTS: set[Role] = set()  # no panel user at all: the ingest API is opened by tokens of its own

EXPECTED: dict[tuple[str, str], set[Role] | Literal["public"]] = {
    ("GET", "/api/ads"): MANAGERS,
    ("GET", "/api/audit"): ADMIN,
    ("POST", "/api/auth/login"): "public",
    ("POST", "/api/auth/logout"): "public",
    ("POST", "/api/auth/logout-everywhere"): EVERYONE,
    ("GET", "/api/auth/me"): EVERYONE,
    ("POST", "/api/auth/password"): EVERYONE,
    ("POST", "/api/auth/refresh"): EVERYONE,  # by cookie
    ("POST", "/api/auth/telegram"): "public",
    ("GET", "/api/docs"): "public",
    ("GET", "/api/funnel"): MANAGERS,
    ("GET", "/api/groups"): MANAGERS,
    ("GET", "/api/groups/exam"): MANAGERS,
    ("GET", "/api/groups/{group_id}"): MANAGERS,
    ("GET", "/api/health"): "public",
    ("GET", "/api/imports"): ADMIN,
    ("POST", "/api/imports"): ADMIN,
    ("GET", "/api/imports/freshness"): EVERYONE,
    ("GET", "/api/imports/{batch_id}"): ADMIN,
    ("POST", "/api/imports/{batch_id}/kind"): ADMIN,
    ("POST", "/api/imports/{batch_id}/mapping"): ADMIN,
    ("GET", "/api/imports/{batch_id}/preview"): ADMIN,
    ("POST", "/api/ingest/lead-events"): BOTS,
    ("POST", "/api/ingest/leads"): BOTS,
    ("GET", "/api/leads"): EVERYONE,
    ("GET", "/api/leads/{lead_id}"): EVERYONE,
    ("GET", "/api/matching"): MANAGERS,
    ("GET", "/api/meta"): EVERYONE,
    ("GET", "/api/openapi.json"): "public",
    ("GET", "/api/operators"): EVERYONE,
    ("GET", "/api/operators/daily"): EVERYONE,
    ("GET", "/api/overview"): EVERYONE,
    ("GET", "/api/quality"): MANAGERS,
    ("GET", "/api/reports"): MANAGERS,
    ("POST", "/api/reports"): MANAGERS,
    ("GET", "/api/reports/link/{token}"): "public",  # by the signature in the address
    ("DELETE", "/api/reports/{report_id}"): ADMIN,
    ("GET", "/api/reports/{report_id}/file"): MANAGERS,
    ("POST", "/api/reports/{report_id}/link"): MANAGERS,
    ("GET", "/api/settings"): ADMIN,
    ("GET", "/api/settings/courses"): ADMIN,
    ("POST", "/api/settings/courses"): ADMIN,
    ("PATCH", "/api/settings/courses/{course_id}"): ADMIN,
    ("GET", "/api/settings/districts"): ADMIN,
    ("POST", "/api/settings/districts"): ADMIN,
    ("PATCH", "/api/settings/districts/{district_id}"): ADMIN,
    ("GET", "/api/settings/operators"): ADMIN,
    ("POST", "/api/settings/operators"): ADMIN,
    ("PATCH", "/api/settings/operators/{operator_id}"): ADMIN,
    ("GET", "/api/settings/organizations"): ADMIN,
    ("PATCH", "/api/settings/organizations/{organization_id}"): ADMIN,
    ("POST", "/api/settings/recalculate"): ADMIN,
    ("GET", "/api/settings/recalculation"): ADMIN,
    ("GET", "/api/settings/unrecognized"): ADMIN,
    ("POST", "/api/settings/unrecognized/assign"): ADMIN,
    ("PUT", "/api/settings/{section}"): ADMIN,
    ("GET", "/api/tabel"): MANAGERS,
    ("GET", "/api/tokens"): ADMIN,
    ("POST", "/api/tokens"): ADMIN,
    ("POST", "/api/tokens/{token_id}/revoke"): ADMIN,
    ("GET", "/api/users"): ADMIN,
    ("POST", "/api/users"): ADMIN,
    ("PATCH", "/api/users/{user_id}"): ADMIN,
}


def api_routes(app: FastAPI) -> set[tuple[str, str]]:
    """(method, path) of everything below /api, including what the OpenAPI schema does not show."""
    found = set()
    for route in iter_route_contexts(app.routes):
        path = route.path or ""
        if path.startswith("/api"):
            found |= {(method, path) for method in (route.methods or {"*"}) - {"HEAD"}}
    return found


def test_table_is_complete(client: TestClient) -> None:
    assert isinstance(client.app, FastAPI)
    routes = api_routes(client.app)
    assert routes - EXPECTED.keys() == set(), "declare in EXPECTED who may use these endpoints"
    assert EXPECTED.keys() - routes == set(), "these endpoints no longer exist"
    in_order = sorted(EXPECTED, key=lambda endpoint: (endpoint[1], endpoint[0]))
    assert list(EXPECTED) == in_order, "keep EXPECTED sorted by path, then by method"


@pytest.mark.parametrize("role", [None, *Role], ids=lambda role: role or "anonymous")
def test_access(client: TestClient, db: Session, add_user: AddUser, role: Role | None) -> None:
    """Calls every endpoint without a body and with ids that do not exist.

    Whoever has access therefore gets an answer such as 200, 404 or 422, but never 401 or 403.
    """
    user = add_user(role) if role else None
    headers = {}
    answers = {}
    for method, path in EXPECTED:
        client.cookies.clear()  # an earlier call may have replaced it, removed it or ended the session
        if user:
            db.refresh(user)
            headers = bearer(user)
            client.cookies.set("tta_refresh", create_token(TokenKind.REFRESH, user.id, user.token_version))
        url = re.sub(r"{[^}]+}", "999999", path)
        answers[method, path] = client.request(method, url, headers=headers).status_code

    refused = {endpoint for endpoint, status in answers.items() if status in {401, 403}}
    assert refused == {
        endpoint for endpoint, allowed in EXPECTED.items() if allowed != "public" and role not in allowed
    }
    if role is None:
        assert {answers[endpoint] for endpoint in refused} == {401}  # "sign in", not "forbidden"
