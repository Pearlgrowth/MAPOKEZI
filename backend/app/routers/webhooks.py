"""Africa's Talking inbound SMS. Owner: Phidel.

Accepts only the fields AT posts; runs the same intake pipeline as POST /requests
with channel='sms'. Returns 200 so AT marks the callback delivered.
"""
from fastapi import APIRouter, Depends, Form
from sqlalchemy.orm import Session

from ..db import get_session
from .requests import intake

router = APIRouter(prefix="/webhooks", tags=["sms"])


@router.post("/sms")
def inbound_sms(
    from_: str = Form(alias="from"),
    text: str = Form(default=""),
    to: str | None = Form(default=None),
    date: str | None = Form(default=None),
    id: str | None = Form(default=None),
    linkId: str | None = Form(default=None),
    db: Session = Depends(get_session),
) -> dict[str, str]:
    intake(db, channel="sms", raw_text=text, from_phone=from_)
    return {"status": "received"}
