"""Staff PIN login, signed tokens and role checks. Owner: Phidel.

- PINs are stored as bcrypt hashes (passlib); the PIN itself is never stored.
- Login takes a PIN only and finds the matching active staff member.
- Tokens are stateless: an HMAC-SHA256-signed payload carrying the staff id,
  name, role and an expiry (8 h, README section 15). No DB lookup per request.
- ``require_role`` enforces the role on a route (403 on mismatch).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import Depends, Header, HTTPException, status
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import Staff

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
TOKEN_TTL_SECONDS = 8 * 60 * 60  # 8 hours


# --- PIN hashing -------------------------------------------------------------

def hash_pin(pin: str) -> str:
    return _pwd.hash(pin)


def verify_pin(pin: str, pin_hash: str) -> bool:
    try:
        return _pwd.verify(pin, pin_hash)
    except (ValueError, TypeError):
        return False


# --- Signed tokens (stdlib HMAC, no extra dependency) ------------------------

def _secret() -> bytes:
    return get_settings().secret_key.encode()


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sign(body: str) -> str:
    return _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())


def issue_token(staff: Staff) -> str:
    payload = {
        "sub": staff.id,
        "name": staff.name,
        "role": str(staff.role),
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    return f"{body}.{_sign(body)}"


def decode_token(token: str) -> dict[str, Any] | None:
    """Return the payload if the signature is valid and not expired, else None."""
    try:
        body, sig = token.split(".", 1)
        if not hmac.compare_digest(sig, _sign(body)):
            return None
        payload = json.loads(_unb64(body))
    except (ValueError, TypeError, json.JSONDecodeError):
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload


# --- Login + request dependencies -------------------------------------------

def authenticate(db: Session, pin: str) -> Staff | None:
    """Find the one active staff member whose PIN matches.

    Returns None for no match AND for an ambiguous match (two staff sharing a PIN):
    logging someone in as the wrong person would misattribute every audit entry, so
    we refuse rather than guess. Demo PINs are distinct, so this never triggers there.
    """
    matches = [
        staff
        for staff in db.scalars(select(Staff).where(Staff.is_active.is_(True)))
        if verify_pin(pin, staff.pin_hash)
    ]
    return matches[0] if len(matches) == 1 else None


def current_staff(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """FastAPI dependency: the staff behind a valid Bearer token, or 401."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    payload = decode_token(authorization.split(" ", 1)[1].strip())
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or expired token")
    return {"id": payload["sub"], "name": payload["name"], "role": payload["role"]}


def require_role(*roles: str):
    """Dependency factory: Depends(require_role("reception")) → 403 if role not allowed."""
    def _dep(staff: dict[str, Any] = Depends(current_staff)) -> dict[str, Any]:
        if roles and staff["role"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "role not permitted")
        return staff
    return _dep
