"""The ingest API: bots send leads and events in real time (TZ 4.9). For their authors: docs/API.md.

It is opened by tokens of its own (services/api_tokens.py). The access token of a panel user does not work
here, and an API token works nowhere else.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.deps import Db
from app.api.errors import ApiError
from app.models import ApiToken
from app.models.enums import TokenScope
from app.schemas.ingest import EventsIn, IngestResult, LeadsIn
from app.services import ingest
from app.services.api_tokens import find_token

MAX_BODY = 1024 * 1024  # bytes; replaces the general limit of the application

_bearer = HTTPBearer(auto_error=False, scheme_name="ApiToken", description="Token from the Settings page")


def allowed(scope: TokenScope) -> Callable[[Db, HTTPAuthorizationCredentials | None], ApiToken]:
    """Dependency that lets in only tokens with this scope."""

    def check(
        db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
    ) -> ApiToken:
        token = find_token(db, credentials.credentials) if credentials else None
        if token is None:
            raise ApiError(401, "token_invalid")
        if scope not in token.scopes:
            raise ApiError(403, "scope_missing", scope=scope)
        return token

    return check


router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/leads", max_body_size=MAX_BODY)
def add_leads(
    body: LeadsIn, db: Db, token: Annotated[ApiToken, Depends(allowed(TokenScope.INGEST_LEADS))]
) -> IngestResult:
    """Send leads. A wrong one does not stop the others: see `errors` in the answer."""
    return ingest.add_leads(db, token, body.leads)


@router.post("/lead-events", max_body_size=MAX_BODY)
def add_lead_events(
    body: EventsIn, db: Db, token: Annotated[ApiToken, Depends(allowed(TokenScope.INGEST_EVENTS))]
) -> IngestResult:
    """Send reactions and comments of leads that the panel knows already."""
    return ingest.add_events(db, token, body.events)
