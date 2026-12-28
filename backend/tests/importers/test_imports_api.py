"""The import endpoints, from the upload to the numbers in the history."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.core.clock import local_today, utc_now
from app.core.config import get_settings
from app.models import AuditLog, ImportBatch, SheetEnrollment, User
from app.models.enums import ImportKind, ImportStatus, Role
from app.services.importers.freshness import DATA_UNTIL
from tests.auth.helpers import bearer, error_of
from tests.factories import make_operator, make_user
from tests.importers.helpers import HEADER, PEOPLE, csv_file, xlsx

MB = 1024 * 1024
SHEET = xlsx(HEADER, *PEOPLE)
UNKNOWN = xlsx(("Ism", "Yoshi"), ("Aliyev Vali", 20))
COLUMNS = {
    "name": "f i sh",
    "phone": "telefon raqami",
    "course": "tanlagan kursi",
    "note": "vaucher boyicha izoh",
}

SignIn = Callable[[Role], None]
Error = tuple[int, str, dict[str, Any]]


@pytest.fixture
def sign_in(client: TestClient, db: Session) -> SignIn:
    """`sign_in(Role.RAHBAR)` makes the client act for a new user with this role."""

    def act_as(role: Role) -> None:
        operator = make_operator(db) if role is Role.OPERATOR else None
        user: User = make_user(
            db, role, full_name="Sinov Foydalanuvchi", operator_id=operator and operator.id
        )
        db.commit()
        client.headers.update(bearer(user))

    return act_as


@pytest.fixture
def admin(client: TestClient, sign_in: SignIn) -> TestClient:
    sign_in(Role.ADMIN)
    return client


def upload(client: TestClient, content: bytes, name: str = "Avgust.xlsx", **form: str) -> Any:
    return client.post("/api/imports", files={"file": (name, content)}, data=form)


def load(client: TestClient, content: bytes, name: str = "Avgust.xlsx", **form: str) -> dict[str, Any]:
    """Upload, agree with the wizard if it appears, and return the finished import."""
    batch = upload(client, content, name, **form).json()
    if batch["status"] == "needs_mapping":
        preview = client.get(f"/api/imports/{batch['id']}/preview").json()
        columns = {field["name"]: field["suggested"] for field in preview["fields"] if field["suggested"]}
        client.post(f"/api/imports/{batch['id']}/mapping", json={"columns": columns})
    finished: dict[str, Any] = client.get(f"/api/imports/{batch['id']}").json()
    return finished


# --- The whole way ----------------------------------------------------------------------------------------


def test_upload_wizard_result(admin: TestClient, db: Session) -> None:
    response = upload(admin, SHEET, "Kursga yozilganlar.xlsx")
    assert response.status_code == 201
    batch = response.json()
    assert batch == {
        "id": batch["id"],
        "kind": "sheet",
        "status": "needs_mapping",
        "file_name": "Kursga yozilganlar.xlsx",
        "file_size": len(SHEET),
        "uploaded_by": {"id": batch["uploaded_by"]["id"], "full_name": "Sinov Foydalanuvchi"},
        "created_at": batch["created_at"],
        "started_at": None,
        "finished_at": None,
        "rows_total": 0,
        "rows_new": 0,
        "rows_updated": 0,
        "rows_skipped": 0,
        "rows_error": 0,
        "summary": {},
        "duplicate": False,
    }

    preview = admin.get(f"/api/imports/{batch['id']}/preview")
    assert preview.status_code == 200
    assert {field["name"]: field["suggested"] for field in preview.json()["fields"]} == COLUMNS
    assert preview.json()["options"] == {"full_snapshot": True}

    answer = {"columns": COLUMNS, "options": {"full_snapshot": False}}
    started = admin.post(f"/api/imports/{batch['id']}/mapping", json=answer)
    assert (started.status_code, started.json()["status"]) == (200, "running")

    done = admin.get(f"/api/imports/{batch['id']}").json()
    assert (done["status"], done["rows_total"], done["rows_new"], done["errors"]) == ("done", 3, 3, [])
    assert db.scalar(select(func.count()).select_from(SheetEnrollment)) == 3


def test_next_file_with_the_same_columns_needs_one_request(admin: TestClient) -> None:
    load(admin, SHEET)
    changed = [(*PEOPLE[0][:4], "keldi"), *PEOPLE[1:], (4, "Rahimov Bek", "00 444 44 44", "Massaj", None)]
    response = upload(admin, csv_file(HEADER, *changed), "Sentabr.csv")
    assert (response.status_code, response.json()["status"]) == (201, "running")
    done = admin.get(f"/api/imports/{response.json()['id']}").json()
    counts = {name: done[f"rows_{name}"] for name in ("total", "new", "updated", "skipped", "error")}
    assert counts == {"total": 4, "new": 1, "updated": 1, "skipped": 2, "error": 0}


def test_same_file_again(admin: TestClient) -> None:
    first = load(admin, SHEET)
    again = upload(admin, SHEET, "nusxa.xlsx")
    assert again.status_code == 200
    assert (again.json()["id"], again.json()["duplicate"]) == (first["id"], True)
    assert again.json()["rows_new"] == 3

    forced = upload(admin, SHEET, force="true")
    assert (forced.status_code, forced.json()["status"], forced.json()["duplicate"]) == (
        201,
        "running",
        False,
    )
    remapped = upload(admin, SHEET, remap="true")
    assert (remapped.status_code, remapped.json()["status"]) == (201, "needs_mapping")


def test_unrecognised_file_asks_for_its_kind(admin: TestClient) -> None:
    batch = upload(admin, UNKNOWN).json()
    assert (batch["kind"], batch["status"]) == (None, "uploaded")
    chosen = admin.post(f"/api/imports/{batch['id']}/kind", json={"kind": "sheet"})
    assert (chosen.status_code, chosen.json()["kind"], chosen.json()["status"]) == (
        200,
        "sheet",
        "needs_mapping",
    )


def test_chosen_kind_with_known_columns_starts_at_once(admin: TestClient) -> None:
    load(admin, UNKNOWN, kind="sheet")
    batch = upload(admin, xlsx(("Ism", "Yoshi"), ("Umarov Said", 30))).json()
    assert batch["kind"] is None
    admin.post(f"/api/imports/{batch['id']}/kind", json={"kind": "sheet"})
    done = admin.get(f"/api/imports/{batch['id']}").json()
    assert (done["status"], done["rows_new"]) == ("done", 1)


def test_failed_file_is_part_of_the_history(admin: TestClient) -> None:
    response = upload(admin, b"%PDF-1.7 \x00", "hujjat.pdf")
    assert response.status_code == 201
    assert response.json()["status"] == "failed"
    assert response.json()["summary"] == {"code": "file_not_table", "params": {}}


def test_wrong_rows_are_reported(admin: TestClient) -> None:
    done = load(admin, xlsx(HEADER, *PEOPLE, (4, None, None, "Massaj", "x")))
    assert done["rows_error"] == 1
    assert done["errors"] == [
        {"row": 5, "column": None, "code": "no_name_and_phone", "params": {"sheet": "Varaq"}}
    ]


def test_upload_is_in_the_audit_trail(admin: TestClient, db: Session) -> None:
    load(admin, SHEET)
    trail = list(db.scalars(select(AuditLog).order_by(AuditLog.id)))
    assert [(entry.action, entry.ip is not None) for entry in trail] == [
        ("import_uploaded", True),
        ("import_mapped", True),
        ("import_done", False),  # written by the job, after the request
    ]
    assert {entry.user_id is not None for entry in trail} == {True}
    assert trail[2].detail == {"kind": "sheet", "new": 3, "updated": 0, "skipped": 0, "error": 0}


# --- Requests that are refused ----------------------------------------------------------------------------


def test_file_is_required(admin: TestClient) -> None:
    requests: list[dict[str, Any]] = [
        {"data": {"kind": "sheet"}},
        {"data": {"file": "matn"}},
        {"json": {}},
        {},
    ]
    for request in requests:
        assert error_of(admin.post("/api/imports", **request)) == (422, "file_required", {})


def test_empty_form_fields_are_ignored(admin: TestClient) -> None:
    assert upload(admin, SHEET, kind="", force="").status_code == 201


@pytest.mark.parametrize(("name", "value"), [("kind", "nima"), ("force", "balki")])
def test_wrong_form_fields(admin: TestClient, name: str, value: str) -> None:
    response = upload(admin, SHEET, **{name: value})
    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [[name]]


def test_large_file_is_refused(admin: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    expected = (413, "file_too_large", {"max_mb": 1})
    assert error_of(upload(admin, bytes(2 * MB))) == expected  # by its declared size
    assert error_of(upload(admin, bytes(MB + 1))) == expected  # by the size of the file itself

    def in_pieces() -> Iterator[bytes]:
        yield b'--b\r\nContent-Disposition: form-data; name="file"; filename="a.csv"\r\n\r\n'
        yield from [bytes(MB)] * 3
        yield b"\r\n--b--\r\n"

    headers = {"Content-Type": "multipart/form-data; boundary=b"}
    chunked = admin.post("/api/imports", content=in_pieces(), headers=headers)
    assert "content-length" not in chunked.request.headers
    assert error_of(chunked) == expected  # by counting what arrives


def test_empty_file_is_refused(admin: TestClient) -> None:
    assert error_of(upload(admin, b"")) == (422, "file_empty", {})


def test_wrong_answers_of_the_wizard(admin: TestClient) -> None:
    address = f"/api/imports/{upload(admin, SHEET).json()['id']}/mapping"
    answers: list[tuple[dict[str, Any], str]] = [
        ({"columns": {}}, "mapping_field_required"),
        ({"columns": {"name": "yo'q"}}, "mapping_unknown_header"),
        ({"columns": {"name": "f i sh"}, "options": {"nima": True}}, "mapping_unknown_option"),
        ({"columns": {"name": "f i sh"}, "values": {"note": {"x": "y"}}}, "mapping_unknown_field"),
    ]
    for body, code in answers:
        status, actual, _params = error_of(admin.post(address, json=body))
        assert (status, actual) == (422, code)
    assert admin.post(address, json={"columns": "x"}).status_code == 422
    assert admin.post(address, json={"columns": COLUMNS}).status_code == 200


def test_finished_import_takes_no_more_answers(admin: TestClient) -> None:
    done = load(admin, SHEET)
    address = f"/api/imports/{done['id']}"
    refused: Error = (409, "import_not_waiting", {})
    assert error_of(admin.get(f"{address}/preview")) == refused
    assert error_of(admin.post(f"{address}/mapping", json={"columns": COLUMNS})) == refused
    assert error_of(admin.post(f"{address}/kind", json={"kind": "sheet"})) == refused


def test_unknown_import(admin: TestClient) -> None:
    assert error_of(admin.get("/api/imports/999")) == (404, "import_not_found", {})
    assert admin.get("/api/imports/0").status_code == 422


# --- History and freshness --------------------------------------------------------------------------------


def test_history_is_paged_and_filtered(admin: TestClient) -> None:
    ids = [upload(admin, content, force="true").json()["id"] for content in (SHEET, UNKNOWN, SHEET)]
    page = admin.get("/api/imports", params={"page": 1, "page_size": 2}).json()
    assert ([item["id"] for item in page["items"]], page["total"]) == ([ids[2], ids[1]], 3)
    assert "errors" not in page["items"][0]
    second = admin.get("/api/imports", params={"page": 2, "page_size": 2}).json()
    assert [item["id"] for item in second["items"]] == [ids[0]]
    sheets = admin.get("/api/imports", params={"kind": "sheet"}).json()
    assert ([item["id"] for item in sheets["items"]], sheets["total"]) == ([ids[2], ids[0]], 2)
    assert admin.get("/api/imports", params={"kind": "ads"}).json()["items"] == []


def test_files_that_need_an_answer_are_found_behind_any_number_of_others(admin: TestClient) -> None:
    unknown = upload(admin, UNKNOWN).json()["id"]
    waiting = upload(admin, SHEET).json()["id"]
    load(admin, csv_file(HEADER, *PEOPLE[:1]), "bir.csv")
    found = admin.get("/api/imports", params={"status": ["uploaded", "needs_mapping"]}).json()
    assert ([item["id"] for item in found["items"]], found["total"]) == ([waiting, unknown], 2)
    assert admin.get("/api/imports", params={"status": "running", "kind": "sheet"}).json()["total"] == 0
    assert admin.get("/api/imports", params={"status": "sleeping"}).status_code == 422


def test_freshness_is_shown_to_everybody(client: TestClient, sign_in: SignIn) -> None:
    sign_in(Role.ADMIN)
    done = load(client, SHEET)
    for role in Role:
        sign_in(role)
        response = client.get("/api/imports/freshness")
        assert response.status_code == 200
        sources = {source.pop("kind"): source for source in response.json()}
        assert sources["sheet"] == {
            "last_import_at": done["finished_at"],
            "data_until": None,
            "as_of": local_today().isoformat(),
            "is_stale": False,
            "limit_days": 7,
        }
        never = {"last_import_at": None, "data_until": None, "as_of": None}
        assert sources["telegram"] == {**never, "is_stale": True, "limit_days": 2}


# --- Access -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("role", [None, Role.RAHBAR, Role.OPERATOR])
def test_body_of_a_stranger_is_not_even_read(
    client: TestClient, sign_in: SignIn, monkeypatch: pytest.MonkeyPatch, role: Role | None
) -> None:
    """Otherwise anybody could fill the disk of the server without an account."""

    def read(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the body must stay unread")

    monkeypatch.setattr(Request, "form", read)
    if role:
        sign_in(role)
    expected: Error = (403, "forbidden", {}) if role else (401, "not_authenticated", {})
    assert error_of(upload(client, SHEET)) == expected


def test_api_description_of_the_upload(client: TestClient) -> None:
    """The frontend generates its types from this schema."""
    schema = client.get("/api/openapi.json").json()
    operation = schema["paths"]["/api/imports"]["post"]
    body = operation["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert body["required"] == ["file"]
    assert set(body["properties"]) == {"file", "kind", "force", "remap"}
    assert {"$ref": "#/components/schemas/ImportKind"} in body["properties"]["kind"]["anyOf"]
    assert "ImportKind" in schema["components"]["schemas"]
    assert {"200", "201"} <= operation["responses"].keys()


def test_home_page_counts_the_age_of_old_data(admin: TestClient, db: Session) -> None:
    """An export of nine days ago that was uploaded today must not be "0 days old" there."""
    finished = {"status": ImportStatus.DONE, "file_name": "x", "sha256": "x", "finished_at": utc_now()}
    until = (local_today() - timedelta(days=9)).isoformat()
    db.add(ImportBatch(kind=ImportKind.TELEGRAM, options={DATA_UNTIL: until}, **finished))
    db.commit()
    alerts = admin.get("/api/overview").json()["alerts"]
    stale = [alert["params"] for alert in alerts if alert["code"] == "import_stale"]
    assert {"source": "telegram", "days": 9} in stale
