"""Tokens of the ingest API for the Settings page (TZ 4.8 page 12, 4.9); for admins only."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select

from app.api.deps import CurrentUser, Db, require
from app.core.permissions import Permission
from app.models import ApiToken
from app.schemas.common import RowId
from app.schemas.tokens import TokenCreate, TokenCreated, TokenOut
from app.services import api_tokens

Admin = Annotated[CurrentUser, Depends(require(Permission.TOKENS_MANAGE))]

router = APIRouter(prefix="/tokens", tags=["tokens"])


@router.get("", response_model=list[TokenOut])
def list_tokens(db: Db, _admin: Admin) -> Sequence[ApiToken]:
    """All tokens: the working ones first, then the newest."""
    return db.scalars(select(ApiToken).order_by(ApiToken.revoked_at.is_not(None), ApiToken.id.desc())).all()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_token(body: TokenCreate, request: Request, db: Db, admin: Admin) -> TokenCreated:
    """The answer holds the token itself. Show it at once: it cannot be read again."""
    token, secret = api_tokens.create_token(db, body, actor=admin.row, request=request)
    db.commit()
    return TokenCreated(**TokenOut.model_validate(token).model_dump(), token=secret)


@router.post("/{token_id}/revoke", response_model=TokenOut)
def revoke_token(token_id: RowId, request: Request, db: Db, admin: Admin) -> ApiToken:
    """The token stops working at once and stays in the list as revoked."""
    token = api_tokens.revoke_token(db, token_id, actor=admin.row, request=request)
    db.commit()
    return token
