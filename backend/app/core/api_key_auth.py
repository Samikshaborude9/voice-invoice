"""Shared API key gate for Voice Invoice HTTP API."""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import settings
from app.core.security import decode_token

# Declares the "X-API-Key" scheme in the OpenAPI schema so Swagger UI shows an
# Authorize button. auto_error=False lets requests with no key reach
# require_api_key() below, which raises a proper 401 (instead of FastAPI's
# generic 403) when a key is required but missing/wrong.
api_key_scheme = APIKeyHeader(
    name="X-API-Key",
    auto_error=False,
    description="Shared Voice Invoice API key. Leave the .env API_KEY empty to disable this in dev.",
)


async def require_api_key(request: Request, api_key: str | None = Security(api_key_scheme)) -> None:
    """Per-route Swagger auth check.

    ApiKeyMiddleware already enforces the key for every real request; this
    dependency exists so FastAPI documents the requirement in /docs and the
    Swagger "Authorize" dialog actually attaches the header on "Try it out".
    """
    if not is_authorized(api_key or extract_api_key(request), _bearer(request)):
        raise HTTPException(
            status_code=401,
            detail="Login required (Authorization: Bearer <token>) or a valid X-API-Key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

# Paths that stay reachable without an API key (probes / OpenAPI UI).
_EXEMPT_PATHS = frozenset(
    {
        "/",
        "/health",
        "/api/v1/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/api/v1/auth/signup",
        "/api/v1/auth/login",
        "/api/v1/auth/google",
        "/api/v1/auth/config",
        "/api/v1/whatsapp/webhook",  # Meta cannot send our key; the webhook checks Meta's signature instead
    }
)


def extract_api_key(request: Request) -> str | None:
    header_key = request.headers.get("x-api-key") or request.headers.get("X-API-Key")
    if header_key and header_key.strip():
        return header_key.strip()

    auth = request.headers.get("authorization") or request.headers.get("Authorization")
    if auth:
        scheme, _, value = auth.partition(" ")
        if scheme.lower() == "bearer" and value.strip():
            return value.strip()
        if scheme.lower() == "apikey" and value.strip():
            return value.strip()
    return None


def api_key_matches(provided: str | None, expected: str) -> bool:
    if not provided or not expected:
        return False
    # compare_digest requires equal-length strings; pad-safe check first.
    if len(provided) != len(expected):
        return secrets.compare_digest(provided, provided) and False
    return secrets.compare_digest(provided, expected)


def _bearer(request: Request) -> str | None:
    auth = request.headers.get("authorization", "")
    scheme, _, value = auth.partition(" ")
    return value.strip() if scheme.lower() == "bearer" and value.strip() else None


def is_authorized(provided_key: str | None, bearer: str | None) -> bool:
    """A valid login token always passes; the shared API key passes unless login is required."""
    if bearer and decode_token(bearer) is not None:
        return True
    if settings.require_login:
        return False
    expected = settings.api_key.strip()
    return True if not expected else api_key_matches(provided_key, expected)


class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        # CORS preflight never sends the API key.
        if request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path.rstrip("/") or "/"
        if path in _EXEMPT_PATHS or path.startswith("/docs") or path.startswith("/redoc"):
            return await call_next(request)

        # No key configured and login not required -> open API (local/dev). Prefer setting API_KEY in .env.
        if not is_authorized(extract_api_key(request), _bearer(request)):
            return JSONResponse(
                status_code=401,
                content={"detail": "Login required or invalid API key."},
                headers={"WWW-Authenticate": "ApiKey"},
            )
        return await call_next(request)
