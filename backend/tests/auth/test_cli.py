"""`python -m app.cli`."""

from __future__ import annotations

import io
import json
import re
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app import cli
from app.models import User
from tests.auth.conftest import AddUser, Trail
from tests.auth.helpers import PASSWORD, sign_in

ADMIN = ["create-admin", "--login", "Shohida", "--name", "Shohida Sinova"]


class Keyboard(io.StringIO):
    """Standard input; `terminal` tells whether a person sits in front of it."""

    def __init__(self, text: str = "", terminal: bool = False) -> None:
        super().__init__(text)
        self.terminal = terminal

    def isatty(self) -> bool:
        return self.terminal


@pytest.fixture(autouse=True)
def test_database(session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.db.session.get_sessionmaker", lambda: session_factory)


def type_password(monkeypatch: pytest.MonkeyPatch, *answers: str) -> Iterator[str]:
    """Answers for the hidden prompts, in order."""
    remaining = iter(answers)
    monkeypatch.setattr("sys.stdin", Keyboard(terminal=True))
    monkeypatch.setattr(cli, "getpass", lambda _prompt: next(remaining))
    return remaining


def test_create_admin_with_password_from_stdin(
    client: TestClient,
    trail: Trail,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("sys.stdin", Keyboard(f"{PASSWORD}\nqolgani o'qilmaydi\n"))
    assert cli.main([*ADMIN, "--password-stdin"]) == 0
    printed = capsys.readouterr()
    assert (printed.out, printed.err) == ("Administrator yaratildi: shohida\n", "")
    user = sign_in(client, "shohida").json()["user"]
    assert (user["role"], user["full_name"]) == ("admin", "Shohida Sinova")
    [created] = trail("user_created")
    assert (created.user_id, created.object_id) == (None, str(user["id"]))


def test_create_admin_at_the_terminal(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    unused = type_password(monkeypatch, "adashdim-1", "adashdim-2", PASSWORD, PASSWORD)
    assert cli.main(ADMIN) == 0
    assert list(unused) == []
    printed = capsys.readouterr()
    assert printed.err == "Parollar bir xil emas, qaytadan kiriting.\n"
    assert PASSWORD not in printed.out
    assert sign_in(client, "shohida").status_code == 200


@pytest.mark.parametrize("terminal", [True, False])
def test_create_admin_with_generated_password(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    terminal: bool,
) -> None:
    if terminal:
        type_password(monkeypatch, "")
    else:
        monkeypatch.setattr("sys.stdin", Keyboard())
    assert cli.main(ADMIN) == 0
    printed = capsys.readouterr().out
    match = re.search(r"^Parol: ((?:[a-z2-9]{4}-){3}[a-z2-9]{4})$", printed, re.MULTILINE)
    assert match, printed
    assert printed.count(match[1]) == 1
    assert sign_in(client, "shohida", match[1]).status_code == 200


def test_generated_passwords_differ() -> None:
    assert len({cli._random_password() for _ in range(50)}) == 50


@pytest.mark.parametrize(
    ("login", "name", "password", "message"),
    [
        ("band", "Ism", PASSWORD, "Bu login band."),
        ("shohida", "Ism", "qisqa", "Parol kamida 8 belgidan iborat bo'lsin."),
        ("shohida", "Ism", "", "Parol kamida 8 belgidan iborat bo'lsin."),
        ("shohida", "Ism", "Shohida", "Parol kamida 8 belgidan iborat bo'lsin."),
        ("shohida.s", "Ism", "Shohida.S", "Parol login bilan bir xil bo'lmasin."),
        ("shohida", "Ism", "12345678", cli.MESSAGES["password_too_simple"]),
        ("shohida", "Ism", "x" * 201, "Parol 200 belgidan oshmasin."),
        ("a b", "Ism", PASSWORD, "Login 3-64 belgi: lotin harflari, raqamlar va . _ @ + - belgilari."),
        ("shohida", " ", PASSWORD, "Ism bo'sh bo'lmasin va 200 belgidan oshmasin."),
    ],
)
def test_create_admin_refused(
    db: Session,
    add_user: AddUser,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    login: str,
    name: str,
    password: str,
    message: str,
) -> None:
    add_user(login="band")
    monkeypatch.setattr("sys.stdin", Keyboard(f"{password}\n"))
    assert cli.main(["create-admin", "--login", login, "--name", name, "--password-stdin"]) == 1
    printed = capsys.readouterr()
    assert (printed.out, printed.err) == ("", f"Xato: {message}\n")
    assert list(db.scalars(select(User.login))) == ["band"]


def test_openapi(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["openapi"]) == 0
    schema = json.loads(capsys.readouterr().out)
    assert schema["info"]["title"] == "TTA nazorat paneli"
    assert "/api/auth/login" in schema["paths"]


@pytest.mark.parametrize("arguments", [[], ["yoq-buyruq"], ["create-admin", "--login", "shohida"]])
def test_wrong_usage(arguments: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stop:
        cli.main(arguments)
    assert stop.value.code == 2
    assert "python -m app.cli" in capsys.readouterr().err


def test_seed_fills_the_dictionaries_once(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["seed"]) == 0
    assert "kurslar 9" in capsys.readouterr().out
    assert cli.main(["seed"]) == 0
    assert "kurslar 0" in capsys.readouterr().out
