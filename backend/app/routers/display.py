"""Public board. The response schema contains ticket codes and counter labels only."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models
from ..config import get_settings
from ..db import get_session
from ..schemas import DisplayOut

router = APIRouter(tags=["display"])


@router.get("/display", response_model=DisplayOut)
def display(db: Session = Depends(get_session)):
    settings = get_settings()
    day = settings.demo_date.isoformat() if settings.demo_mode else func.date("now", "+3 hours")
    today = func.date(models.QueueTicket.issued_at, "+3 hours") == day
    active = db.scalars(select(models.QueueTicket).where(
        today, models.QueueTicket.status.in_((models.TicketStatus.CALLED, models.TicketStatus.SERVING)),
    ).order_by(models.QueueTicket.called_at, models.QueueTicket.id)).all()
    waiting = db.scalars(select(models.QueueTicket.display_code).where(
        today, models.QueueTicket.status == models.TicketStatus.WAITING,
    ).order_by(models.QueueTicket.issued_at, models.QueueTicket.id).limit(12)).all()
    return DisplayOut(now_serving=[{"code": row.display_code,
                                    "counter": row.counter.name if row.counter else ""}
                                   for row in active], next_up=list(waiting))
