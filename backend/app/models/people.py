"""Organisations, panel users and call-centre operators."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedMixin, TimestampMixin, code_column
from app.models.enums import Role


class Organization(CreatedMixin, Base):
    """The training centre itself. `aliases` decide which voucher citizens are "ours"."""

    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    short_name: Mapped[str] = mapped_column(String(50))
    aliases: Mapped[list[str]] = mapped_column(default=list)


class Operator(CreatedMixin, Base):
    """A call-centre operator, recognised in imports by Telegram id, username or displayed name."""

    __tablename__ = "operators"

    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str] = mapped_column(String(120))
    telegram_username: Mapped[str | None] = mapped_column(String(64), unique=True)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    aliases: Mapped[list[str]] = mapped_column(default=list)
    counts_in_reports: Mapped[bool] = mapped_column(default=True)
    is_active: Mapped[bool] = mapped_column(default=True)


class User(TimestampMixin, Base):
    """A person who can open the panel."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200))
    login: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(code_column(Role))
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    operator_id: Mapped[int | None] = mapped_column(ForeignKey("operators.id", ondelete="SET NULL"))
    is_active: Mapped[bool] = mapped_column(default=True)
    # Bumped on password change or deactivation: older tokens stop working at once.
    token_version: Mapped[int] = mapped_column(default=0)
    last_login_at: Mapped[datetime | None]

    operator: Mapped[Operator | None] = relationship()
