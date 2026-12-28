"""Process configuration: everything here comes from environment variables (or a local `.env`).

Business settings that the owner edits in the UI (status map, matching thresholds, working hours…)
live in the database instead, see `app/services/app_settings.py`.
"""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, ValidationError, model_validator
from pydantic_core import PydanticCustomError
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent
MIN_SECRET_LENGTH = 32
# Read by the person who installs the panel, like the messages of docker-compose.yml, hence in Uzbek.
SECRET_KEY_HELP = (
    f"SECRET_KEY yozilmagan yoki {MIN_SECRET_LENGTH} belgidan qisqa: .env faylidagi shu qatorga uzun "
    "tasodifiy matn yozing (yaratish buyrug'i .env.example da)."
)


class Settings(BaseSettings):
    """Typed view of the environment. Names map to upper-case variables: `database_url` -> `DATABASE_URL`."""

    # An empty line such as `TELEGRAM_BOT_TOKEN=` in .env means "not set", not "set to an empty text".
    # Error messages must not quote the values: they end up in the log, and some of the values are secrets.
    model_config = SettingsConfigDict(
        env_file=(REPO_DIR / ".env", ".env"), extra="ignore", env_ignore_empty=True, hide_input_in_errors=True
    )

    environment: Literal["dev", "test", "prod"] = "dev"  # "prod" insists on a SECRET_KEY
    database_url: str = f"sqlite:///{BACKEND_DIR / 'data' / 'panel.sqlite3'}"
    data_dir: Path = BACKEND_DIR / "data"

    # Signs the sessions. A default written here would be as public as this file: anybody could make an
    # administrator's token with it. So a process without a key makes one up; its sessions end when it stops.
    secret_key: SecretStr = Field(default_factory=lambda: SecretStr(secrets.token_urlsafe(48)))
    access_token_minutes: int = Field(default=30, ge=1, le=24 * 60)
    refresh_token_days: int = Field(default=30, ge=1, le=365)
    cookie_secure: bool = True

    # Telegram Mini App: only used to verify the `initData` signature, never to call the Bot API.
    telegram_bot_token: SecretStr | None = None
    telegram_init_max_age_minutes: int = Field(default=24 * 60, ge=1)

    max_upload_mb: int = Field(default=200, ge=1, le=2048)
    keep_uploads: bool = False
    login_max_attempts: int = Field(default=5, ge=1)
    login_window_minutes: int = Field(default=15, ge=1)
    trusted_proxy_count: int = Field(default=0, ge=0)
    enable_docs: bool = True  # on a server only when .env says so, see `_no_docs_by_accident`

    frontend_dist: Path = REPO_DIR / "frontend" / "dist"

    @model_validator(mode="after")
    def _check_secret_key(self) -> Settings:
        is_missing = self.environment == "prod" and self.has_temporary_key
        if is_missing or len(self.secret_key.get_secret_value()) < MIN_SECRET_LENGTH:
            raise PydanticCustomError("secret_key", SECRET_KEY_HELP)
        return self

    @model_validator(mode="after")
    def _no_docs_by_accident(self) -> Settings:
        """A line that is missing in the .env of a server must not publish the description of the API."""
        if self.environment == "prod" and "enable_docs" not in self.model_fields_set:
            self.enable_docs = False
        return self

    @property
    def has_temporary_key(self) -> bool:
        """No SECRET_KEY was given, so this process has made one up."""
        return "secret_key" not in self.model_fields_set

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"


@lru_cache
def get_settings() -> Settings:
    """The settings of this process. A mistake in them ends the program with a sentence, not a traceback."""
    try:
        return Settings()
    except ValidationError as error:
        problems = [
            ": ".join([*(str(name).upper() for name in problem["loc"]), problem["msg"]])
            for problem in error.errors()
        ]
        raise SystemExit("\n".join(problems)) from None
