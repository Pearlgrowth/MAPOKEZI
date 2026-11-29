"""Demo-only endpoints. Disabled unless DEMO_MODE=true."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import require_role
from ..config import get_settings
from ..db import get_session
from .requests import _pipeline, _detail
from ..schemas import SimulateSmsIn

router = APIRouter(prefix="/dev", tags=["dev"])


@router.post("/simulate-sms", status_code=201)
def simulate_sms(body: SimulateSmsIn, db: Session = Depends(get_session),
                 user: dict = Depends(require_role("reception", "admin"))):
    if not get_settings().demo_mode:
        raise HTTPException(404)
    row = _pipeline(db, text=body.text, channel="simulated",
                    source_phone=body.from_phone, actor_id=user["id"])
    return _detail(row)
