"""Demo-only endpoints. Disabled unless DEMO_MODE=true.

README lists this as admin-role; in demo mode it is gated by DEMO_MODE only so the
inbox's "Simulate SMS" button works without a login during the demo.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_session
from ..schemas import RequestDetail, SimulateSmsIn
from .requests import _detail, intake

router = APIRouter(prefix="/dev", tags=["dev"])


@router.post("/simulate-sms", response_model=RequestDetail, status_code=201)
def simulate_sms(body: SimulateSmsIn, db: Session = Depends(get_session)) -> RequestDetail:
    if not get_settings().demo_mode:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    req = intake(db, channel="simulated", raw_text=body.text, from_phone=body.from_phone)
    return _detail(db, req)
