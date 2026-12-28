"""HTTP API. Every router is mounted under `/api`; register a new one in `create_api_router`."""

from __future__ import annotations

from fastapi import APIRouter


def create_api_router() -> APIRouter:
    # Imported here and not at the top: services raise `app.api.errors.ApiError`, and loading that module
    # must not pull in the routes, which import the same services.
    from app.api.errors import REFUSALS
    from app.api.routes import (
        ads,
        auth,
        dictionaries,
        funnel,
        groups,
        health,
        imports,
        ingest,
        leads,
        matching,
        meta,
        operators,
        overview,
        quality,
        reports,
        settings,
        tabel,
        tokens,
        users,
    )

    api_router = APIRouter(responses=REFUSALS)
    api_router.include_router(health.router)
    api_router.include_router(auth.router)
    api_router.include_router(imports.router)
    api_router.include_router(meta.router)
    api_router.include_router(overview.router)
    api_router.include_router(leads.router)
    api_router.include_router(operators.router)
    api_router.include_router(funnel.router)
    api_router.include_router(matching.router)
    api_router.include_router(groups.router)
    api_router.include_router(tabel.router)
    api_router.include_router(ads.router)
    api_router.include_router(quality.router)
    api_router.include_router(reports.router)
    api_router.include_router(settings.router)
    api_router.include_router(dictionaries.router)
    api_router.include_router(ingest.router)
    api_router.include_router(tokens.router)
    api_router.include_router(users.router)
    api_router.include_router(users.audit_router)
    return api_router
