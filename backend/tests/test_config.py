"""Settings read from the environment, above all from the .env file that an installation starts with."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import DEV_SECRET, MIN_SECRET_LENGTH, REPO_DIR, Settings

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
    with pytest.raises(ValidationError, match="SECRET_KEY must be set"):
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


@pytest.mark.parametrize("secret", ["short", "x" * (MIN_SECRET_LENGTH - 1), DEV_SECRET])
def test_production_refuses_a_weak_secret(monkeypatch: pytest.MonkeyPatch, secret: str) -> None:
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.setenv("SECRET_KEY", secret)
    with pytest.raises(ValidationError, match="SECRET_KEY must be set"):
        Settings(_env_file=None)


def test_sample_file_is_closed_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_KEY", SECRET)
    settings = _settings(SAMPLE)
    assert (settings.cookie_secure, settings.enable_docs, settings.keep_uploads) == (True, False, False)
    assert settings.trusted_proxy_count == 1


def test_sample_file_names_only_known_settings() -> None:
    known = {name.upper() for name in Settings.model_fields} | {"POSTGRES_PASSWORD", "PANEL_PORT"}
    lines = SAMPLE.read_text("utf-8").splitlines()
    assert {line.split("=")[0] for line in lines if line and not line.startswith("#")} <= known
