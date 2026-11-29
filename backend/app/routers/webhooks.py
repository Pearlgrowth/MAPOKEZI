"""Bounded inbound SMS endpoint; synthetic SMS uses the same request pipeline."""
from collections import defaultdict, deque
from time import monotonic

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..phone import normalise_phone
from .requests import _pipeline, _detail

router = APIRouter(prefix="/webhooks", tags=["sms"])
_rate: dict[str, deque[float]] = defaultdict(deque)
_ALLOWED = {"from", "to", "text", "date", "id"}


@router.post("/sms")
async def inbound_sms(request: Request):
    fields = dict(await request.form())
    if set(fields) - _ALLOWED or not {"from", "text"} <= set(fields):
        raise HTTPException(422, "unexpected or missing webhook fields")
    try:
        phone = normalise_phone(str(fields["from"]))
    except ValueError as exc:
        raise HTTPException(422, "invalid sender") from exc
    now = monotonic()
    recent = _rate[phone]
    while recent and now - recent[0] > 60:
        recent.popleft()
    if len(recent) >= 10:
        raise HTTPException(429, "rate limit exceeded")
    recent.append(now)
    with SessionLocal() as db:
        try:
            row = _pipeline(db, text=str(fields["text"]), channel="sms",
                            source_phone=phone, actor_id=None)
            db.commit()
            return _detail(row)
        except Exception:
            db.rollback()
            raise
