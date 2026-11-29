from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..auth import require_role
from ..db import get_session
from ..schemas import SlotOut

router = APIRouter(prefix="/slots", tags=["inbox"])


@router.get("", response_model=list[SlotOut])
def free_slots(clinic: str | None = None, from_: datetime | None = Query(None, alias="from"),
               to: datetime | None = None, db: Session = Depends(get_session),
               _user: dict = Depends(require_role("reception", "admin"))):
    query = select(models.Slot, models.Clinic.code).join(models.Clinic).where(models.Slot.is_booked.is_(False))
    if clinic:
        query = query.where(models.Clinic.code == clinic.upper())
    if from_:
        query = query.where(models.Slot.start_at >= from_)
    if to:
        query = query.where(models.Slot.start_at <= to)
    rows = db.execute(query.order_by(models.Slot.start_at)).all()
    return [SlotOut(id=slot.id, clinic=code, doctor=slot.doctor or "", start_at=slot.start_at,
                    end_at=slot.end_at) for slot, code in rows]
