"""Process configuration: everything here comes from environment variables (or a local `.env`).

Business settings that the owner edits in the UI (status map, matching thresholds, working hours…)
live in the database instead, see `app/services/app_settings.py`.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent
DEV_SECRET = "dev-only-secret-change-me-before-production"  # noqa: S105 - rejected when environment=prod
MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """Typed view of the environment. Names map to upper-case variables: `database_url` -> `DATABASE_URL`."""

    # An empty line such as `TELEGRAM_BOT_TOKEN=` in .env means "not set", not "set to an empty text".
    model_config = SettingsConfigDict(
        env_file=(REPO_DIR / ".env", ".env"), extra="ignore", env_ignore_empty=True
    )

    environment: Literal["dev", "test", "prod"] = "dev"
    database_url: str = f"sqlite:///{BACKEND_DIR / 'data' / 'panel.sqlite3'}"
    data_dir: Path = BACKEND_DIR / "data"

    secret_key: SecretStr = SecretStr(DEV_SECRET)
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
    enable_docs: bool = True

    frontend_dist: Path = REPO_DIR / "frontend" / "dist"

    @model_validator(mode="after")
    def _check_production(self) -> Settings:
        if self.environment != "prod":
            return self
        secret = self.secret_key.get_secret_value()
        if secret == DEV_SECRET or len(secret) < MIN_SECRET_LENGTH:
            raise ValueError(
                f"SECRET_KEY must be set and at least {MIN_SECRET_LENGTH} characters in production"
            )
        return self

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"


@lru_cache
def get_settings() -> Settings:
    return Settings()
