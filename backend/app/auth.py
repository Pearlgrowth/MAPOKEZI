"""PIN authentication and short-lived signed staff tokens."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_session
from .models import Staff


def _secret() -> str:
    settings = get_settings()
    key = settings.secret_key
    if not settings.demo_mode and (key == "change-me" or len(key) < 32):
        raise HTTPException(503, "Authentication is not configured")
    return key


def issue_token(staff: Staff, *, now: int | None = None) -> str:
    payload = {"sub": staff.id, "role": str(staff.role), "name": staff.name,
               "exp": (now or int(time.time())) + 8 * 60 * 60}
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).rstrip(b"=")
    signature = hmac.new(_secret().encode(), body, hashlib.sha256).digest()
    return body.decode() + "." + base64.urlsafe_b64encode(signature).rstrip(b"=").decode()


def _decode_token(token: str, *, now: int | None = None) -> dict:
    try:
        body_text, signature_text = token.split(".", 1)
        body = body_text.encode()
        signature = base64.urlsafe_b64decode(signature_text + "=" * (-len(signature_text) % 4))
        expected = hmac.new(_secret().encode(), body, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        payload = json.loads(base64.urlsafe_b64decode(body_text + "=" * (-len(body_text) % 4)))
        if not isinstance(payload.get("sub"), int) or int(payload.get("exp", 0)) <= (now or int(time.time())):
            raise ValueError
        return payload
    except Exception as exc:
        raise HTTPException(401, "Invalid or expired credentials") from exc


def current_staff(authorization: str | None = Header(default=None),
                  db: Session = Depends(get_session)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Invalid or expired credentials")
    payload = _decode_token(authorization[7:])
    staff = db.get(Staff, payload["sub"])
    if staff is None or not staff.is_active:
        raise HTTPException(401, "Invalid or expired credentials")
    return {"id": staff.id, "name": staff.name, "role": str(staff.role)}


def require_role(*roles: str):
    allowed = set(roles)

    def _dep(authorization: str | None = Header(default=None),
             db: Session = Depends(get_session)) -> dict:
        user = current_staff(authorization, db)
        if user["role"] not in allowed:
            raise HTTPException(403, "Insufficient role")
        return user
    return _dep
