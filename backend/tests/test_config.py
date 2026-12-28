"""Settings read from the environment, above all from the .env file that an installation starts with."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import BACKEND_DIR, MIN_SECRET_LENGTH, REPO_DIR, SECRET_KEY_HELP, Settings

SAMPLE = REPO_DIR / ".env.example"
SECRET = "synthetic-secret-that-is-long-enough-for-prod"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the file counts here, not the variables that conftest.py or the CI machine set."""
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def _settings(file: Path) -> Settings:
    return Settings(_env_file=file)


def test_sample_file_needs_only_a_secret(tmp_path: Path) -> None:
    file = tmp_path / ".env"
    file.write_text(SAMPLE.read_text("utf-8").replace("SECRET_KEY=\n", f"SECRET_KEY={SECRET}\n"), "utf-8")
    settings = _settings(file)
    assert settings.environment == "prod"
    assert settings.secret_key.get_secret_value() == SECRET
    assert settings.telegram_bot_token is None


def test_sample_file_without_a_secret_does_not_start() -> None:
    with pytest.raises(ValidationError, match="SECRET_KEY yozilmagan"):
        _settings(SAMPLE)


def test_empty_values_leave_the_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Docker Compose passes empty lines of .env on as empty variables."""
    file = tmp_path / ".env"
    file.write_text("MAX_UPLOAD_MB=\n")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setenv("LOGIN_MAX_ATTEMPTS", "")
    settings = _settings(file)
    assert settings.telegram_bot_token is None
    assert (settings.max_upload_mb, settings.login_max_attempts) == (200, 5)


@pytest.mark.parametrize("environment", ["", "dev", "prod"])
@pytest.mark.parametrize("secret", ["short", "x" * (MIN_SECRET_LENGTH - 1)])
def test_weak_secret_is_refused(monkeypatch: pytest.MonkeyPatch, environment: str, secret: str) -> None:
    monkeypatch.setenv("ENVIRONMENT", environment)
    monkeypatch.setenv("SECRET_KEY", secret)
    with pytest.raises(ValidationError, match="SECRET_KEY yozilmagan"):
        Settings(_env_file=None)


def test_without_a_secret_every_process_makes_up_its_own(tmp_path: Path) -> None:
    """A fixed one would be public: with it anybody could make the token of an administrator."""
    file = tmp_path / ".env"
    file.write_text("ENVIRONMENT=\nSECRET_KEY=\n")
    first, second = _settings(file), _settings(file)
    assert first.has_temporary_key
    assert len(first.secret_key.get_secret_value()) >= MIN_SECRET_LENGTH
    assert first.secret_key != second.secret_key


@pytest.mark.parametrize("line", ["SECRET_KEY=maxfiy", "MAX_UPLOAD_MB=maxfiy"])
def test_errors_do_not_quote_the_values(tmp_path: Path, line: str) -> None:
    """They end up in the log. Not only the wrong value was shown there, but also its neighbours."""
    file = tmp_path / ".env"
    file.write_text(f"ENVIRONMENT=prod\nTELEGRAM_BOT_TOKEN=000:maxfiy\n{line}\n")
    with pytest.raises(ValidationError) as error:
        _settings(file)
    assert "maxfiy" not in str(error.value)


@pytest.mark.parametrize("command", [["app.cli", "openapi"], ["alembic", "current"]])
def test_commands_name_the_mistake_in_one_line(command: list[str]) -> None:
    """The person who installs the panel sees what to do, not a traceback."""
    environment = {**os.environ, "ENVIRONMENT": "prod", "SECRET_KEY": "maxfiy"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-m", *command], cwd=BACKEND_DIR, env=environment, capture_output=True, text=True
    )
    assert (result.returncode, result.stdout, result.stderr) == (1, "", f"{SECRET_KEY_HELP}\n")


def test_sample_file_is_closed_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_KEY", SECRET)
    settings = _settings(SAMPLE)
    assert (settings.cookie_secure, settings.enable_docs, settings.keep_uploads) == (True, False, False)
    assert settings.trusted_proxy_count == 1


def test_sample_file_names_only_known_settings() -> None:
    known = {name.upper() for name in Settings.model_fields} | {"POSTGRES_PASSWORD", "PANEL_PORT"}
    lines = SAMPLE.read_text("utf-8").splitlines()
    assert {line.split("=")[0] for line in lines if line and not line.startswith("#")} <= known


@pytest.mark.parametrize(
    ("line", "is_public"),
    [("", False), ("ENABLE_DOCS=", False), ("ENABLE_DOCS=false", False), ("ENABLE_DOCS=true", True)],
)
def test_server_shows_the_api_docs_only_when_told_to(tmp_path: Path, line: str, is_public: bool) -> None:
    file = tmp_path / ".env"
    file.write_text(f"ENVIRONMENT=prod\nSECRET_KEY={SECRET}\n{line}\n")
    assert _settings(file).enable_docs is is_public
    file.write_text(line)
    assert _settings(file).enable_docs is (line != "ENABLE_DOCS=false")  # on the computer of a developer
