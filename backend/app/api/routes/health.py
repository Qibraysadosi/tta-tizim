"""Liveness probe used by Docker and the reverse proxy."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__
from app.db.session import get_db

router = APIRouter(tags=["health"])


class Health(BaseModel):
    status: Literal["ok"]
    version: str


@router.get("/health")
def health(db: Annotated[Session, Depends(get_db)]) -> Health:
    db.execute(text("SELECT 1"))
    return Health(status="ok", version=__version__)
