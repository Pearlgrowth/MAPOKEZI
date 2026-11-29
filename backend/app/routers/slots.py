from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require_role
from ..db import get_session
from ..models import Clinic, Slot
from ..schemas import SlotOut

router = APIRouter(prefix="/slots", tags=["inbox"])


@router.get("", response_model=list[SlotOut])
def free_slots(
    clinic: str | None = None,
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = None,
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("reception", "admin")),
) -> list[SlotOut]:
    """Free slots for a clinic within an optional window, earliest first."""
    stmt = select(Slot, Clinic).join(Clinic, Slot.clinic_id == Clinic.id).where(Slot.is_booked.is_(False))
    if clinic is not None:
        stmt = stmt.where(Clinic.code == clinic)
    if from_ is not None:
        stmt = stmt.where(Slot.start_at >= from_)
    if to is not None:
        stmt = stmt.where(Slot.start_at <= to)
    stmt = stmt.order_by(Slot.start_at)
    return [
        SlotOut(id=s.id, clinic=c.code, doctor=s.doctor or "", start_at=s.start_at, end_at=s.end_at)
        for s, c in db.execute(stmt).all()
    ]
