"""HTTP API. Every router is mounted under `/api`; register a new one in `create_api_router`."""

from __future__ import annotations

from fastapi import APIRouter


def create_api_router() -> APIRouter:
    # Imported here and not at the top: services raise `app.api.errors.ApiError`, and loading that module
    # must not pull in the routes, which import the same services.
    from app.api.routes import auth, health, imports, users

    api_router = APIRouter()
    api_router.include_router(health.router)
    api_router.include_router(auth.router)
    api_router.include_router(imports.router)
    api_router.include_router(users.router)
    api_router.include_router(users.audit_router)
    return api_router
