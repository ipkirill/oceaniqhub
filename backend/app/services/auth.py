"""Password unlock roles — no username. Long-lived signed sessions."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from enum import Enum
from typing import Annotated, Optional

from fastapi import Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.core.config import Settings

# ~10 years — “never kick out” for a home hub
SESSION_TTL_SEC = 10 * 365 * 24 * 3600


class Role(str, Enum):
    GUEST = "guest"
    ADMIN = "admin"
    DEVELOPER = "developer"


ROLE_RANK = {Role.GUEST: 0, Role.ADMIN: 1, Role.DEVELOPER: 2}


class UnlockRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class AuthSession(BaseModel):
    role: Role
    token: str = ""
    expires_at: int = 0  # unix


class AuthStatus(BaseModel):
    role: Role
    expires_at: int = 0
    admin_configured: bool = True
    developer_configured: bool = True


def _secret(settings: Settings) -> bytes:
    raw = (settings.auth_secret or "").strip()
    if not raw:
        # Derive stable-enough secret from password material so tokens survive restart
        # without forcing AUTH_SECRET in every install (still set AUTH_SECRET in prod).
        material = f"{settings.auth_admin_password}|{settings.auth_developer_password}|oceaniqhub"
        raw = hashlib.sha256(material.encode()).hexdigest()
    return raw.encode("utf-8")


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + pad)


def issue_token(role: Role, settings: Settings) -> AuthSession:
    now = int(time.time())
    exp = now + SESSION_TTL_SEC
    payload = {"role": role.value, "iat": now, "exp": exp, "v": 1}
    body = _b64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = _b64url(hmac.new(_secret(settings), body.encode("ascii"), hashlib.sha256).digest())
    return AuthSession(role=role, token=f"{body}.{sig}", expires_at=exp)


def parse_token(token: str, settings: Settings) -> tuple[Role, int]:
    try:
        body, sig = token.split(".", 1)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="invalid token") from exc
    expect = _b64url(hmac.new(_secret(settings), body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(expect, sig):
        raise HTTPException(status_code=401, detail="invalid token")
    try:
        payload = json.loads(_b64url_decode(body).decode("utf-8"))
        role = Role(payload["role"])
        exp = int(payload["exp"])
    except Exception as exc:
        raise HTTPException(status_code=401, detail="invalid token") from exc
    if exp < int(time.time()):
        raise HTTPException(status_code=401, detail="session expired")
    return role, exp


def verify_token(token: str, settings: Settings) -> Role:
    role, _exp = parse_token(token, settings)
    return role


def token_from_headers(
    authorization: Optional[str],
    x_oceaniq_token: Optional[str],
) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip() or None
    if x_oceaniq_token:
        return x_oceaniq_token.strip() or None
    return None


def unlock_with_password(password: str, settings: Settings) -> AuthSession:
    pwd = password.strip()
    admin = (settings.auth_admin_password or "").strip()
    dev = (settings.auth_developer_password or "").strip()
    # Developer first if both match same string
    if dev and secrets.compare_digest(pwd, dev):
        return issue_token(Role.DEVELOPER, settings)
    if admin and secrets.compare_digest(pwd, admin):
        return issue_token(Role.ADMIN, settings)
    raise HTTPException(status_code=401, detail="wrong password")


def role_from_request(
    request: Request,
    authorization: Annotated[Optional[str], Header()] = None,
    x_oceaniq_token: Annotated[Optional[str], Header(alias="X-Oceaniq-Token")] = None,
) -> Role:
    settings: Settings = request.app.state.settings
    raw = token_from_headers(authorization, x_oceaniq_token)
    if not raw:
        return Role.GUEST
    try:
        return verify_token(raw, settings)
    except HTTPException:
        return Role.GUEST


def status_from_request(
    request: Request,
    authorization: Annotated[Optional[str], Header()] = None,
    x_oceaniq_token: Annotated[Optional[str], Header(alias="X-Oceaniq-Token")] = None,
) -> AuthStatus:
    settings: Settings = request.app.state.settings
    admin_ok = bool((settings.auth_admin_password or "").strip())
    dev_ok = bool((settings.auth_developer_password or "").strip())
    raw = token_from_headers(authorization, x_oceaniq_token)
    if not raw:
        return AuthStatus(
            role=Role.GUEST,
            expires_at=0,
            admin_configured=admin_ok,
            developer_configured=dev_ok,
        )
    try:
        role, exp = parse_token(raw, settings)
        return AuthStatus(
            role=role,
            expires_at=exp,
            admin_configured=admin_ok,
            developer_configured=dev_ok,
        )
    except HTTPException:
        return AuthStatus(
            role=Role.GUEST,
            expires_at=0,
            admin_configured=admin_ok,
            developer_configured=dev_ok,
        )


def require_role(minimum: Role):
    def _dep(role: Annotated[Role, Depends(role_from_request)]) -> Role:
        if ROLE_RANK[role] < ROLE_RANK[minimum]:
            raise HTTPException(status_code=403, detail="forbidden")
        return role

    return _dep


RequireAdmin = Annotated[Role, Depends(require_role(Role.ADMIN))]
RequireDeveloper = Annotated[Role, Depends(require_role(Role.DEVELOPER))]
CurrentRole = Annotated[Role, Depends(role_from_request)]
