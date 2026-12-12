"""Password hashing (stdlib scrypt) and login tokens (JWT)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings

logger = logging.getLogger("voice_invoice.auth")
_N, _R, _P = 2**14, 8, 1
_ALGO = "HS256"
_EPHEMERAL_SECRET = secrets.token_urlsafe(48)  # used only when JWT_SECRET is unset (tokens die on restart)


def _secret() -> str:
    if settings.jwt_secret:
        return settings.jwt_secret
    logger.warning("JWT_SECRET is empty - using a temporary secret; everyone is logged out on restart.")
    return _EPHEMERAL_SECRET


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return "scrypt${}${}${}${}${}".format(_N, _R, _P, base64.b64encode(salt).decode(), base64.b64encode(digest).decode())


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        _, n, r, p, salt, digest = stored.split("$")
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(got, base64.b64decode(digest))
    except (ValueError, TypeError):
        return False


def create_token(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": user_id, "email": email, "iat": now, "exp": now + timedelta(minutes=settings.jwt_expire_minutes)}
    return jwt.encode(claims, _secret(), algorithm=_ALGO)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, _secret(), algorithms=[_ALGO])
    except jwt.PyJWTError:
        return None
