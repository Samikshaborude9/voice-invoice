"""Sign up, sign in and Google sign-in. Responses carry a bearer token the frontend sends on every call."""

from __future__ import annotations

import re
import time
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_key_auth import _bearer
from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_token, decode_token, hash_password, verify_password
from app.models import User

auth = APIRouter(prefix="/auth", tags=["auth"])
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_DUMMY_HASH = hash_password("not-a-real-password")  # keeps login timing the same for unknown emails
_failures: dict[str, list[float]] = {}
_MAX_FAILURES, _WINDOW = 8, 15 * 60


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=200)

    @field_validator("email")
    @classmethod
    def clean_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL.match(v):
            raise ValueError("Enter a valid email address")
        return v


class SignupIn(Credentials):
    name: str = Field(default="", max_length=150)
    password: str = Field(min_length=8, max_length=200)


class GoogleIn(BaseModel):
    credential: str = Field(min_length=10, max_length=4000)  # ID token from Google Identity Services


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    name: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def _token_for(user: User) -> TokenOut:
    return TokenOut(
        access_token=create_token(str(user.id), user.email),
        user=UserOut(id=user.id, email=user.email, name=user.name),
    )


def _throttle(key: str) -> None:
    now = time.time()
    recent = [t for t in _failures.get(key, []) if now - t < _WINDOW]
    _failures[key] = recent
    if len(recent) >= _MAX_FAILURES:
        raise HTTPException(status_code=429, detail="Too many failed attempts. Try again in a few minutes.")


@auth.get("/config")
def config() -> dict:
    return {"google_client_id": settings.google_client_id or None, "allow_signup": settings.allow_signup}


@auth.post("/signup", response_model=TokenOut, status_code=201)
def signup(body: SignupIn, db: Session = Depends(get_db)) -> TokenOut:
    if not settings.allow_signup:
        raise HTTPException(status_code=403, detail="Sign-up is closed. Ask the owner for an account.")
    if db.scalar(select(User).where(User.email == body.email)):
        raise HTTPException(status_code=409, detail="This email is already registered. Sign in instead.")
    user = User(email=body.email, name=body.name.strip(), password_hash=hash_password(body.password),
                last_login_at=datetime.now(timezone.utc))
    db.add(user)
    db.commit()
    return _token_for(user)


@auth.post("/login", response_model=TokenOut)
def login(body: Credentials, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    key = f"{body.email}|{request.client.host if request.client else ''}"
    _throttle(key)
    user = db.scalar(select(User).where(User.email == body.email))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not (user and ok and user.is_active):
        _failures.setdefault(key, []).append(time.time())
        hint = " Try 'Continue with Google'." if user and not user.password_hash else ""
        raise HTTPException(status_code=401, detail="Wrong email or password." + hint)
    _failures.pop(key, None)
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return _token_for(user)


def _verify_google(credential: str) -> dict:
    if not settings.google_client_id:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured")
    try:
        res = httpx.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": credential}, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not reach Google. Try again.")
    info = res.json() if res.status_code == 200 else {}
    # tokeninfo checks signature and expiry; we check it was issued for OUR app and the email is verified.
    if info.get("aud") != settings.google_client_id or str(info.get("email_verified")).lower() != "true" or not info.get("sub"):
        raise HTTPException(status_code=401, detail="Google sign-in failed")
    return info


@auth.post("/google", response_model=TokenOut)
def google_login(body: GoogleIn, db: Session = Depends(get_db)) -> TokenOut:
    info = _verify_google(body.credential)
    email = str(info["email"]).lower()
    user = db.scalar(select(User).where(User.google_sub == info["sub"])) or db.scalar(select(User).where(User.email == email))
    if user is None:
        if not settings.allow_signup:
            raise HTTPException(status_code=403, detail="Sign-up is closed. Ask the owner for an account.")
        user = User(email=email, name=str(info.get("name") or ""), google_sub=info["sub"], is_active=True)
        db.add(user)
    elif not user.google_sub:
        user.google_sub = info["sub"]  # first Google login for an email/password account: link them
    if not user.is_active:
        raise HTTPException(status_code=401, detail="This account is disabled")
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    return _token_for(user)


@auth.get("/me", response_model=UserOut)
def me(request: Request, db: Session = Depends(get_db)) -> UserOut:
    claims = decode_token(_bearer(request) or "")
    user = db.get(User, uuid.UUID(claims["sub"])) if claims else None
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Not signed in")
    return UserOut(id=user.id, email=user.email, name=user.name)
