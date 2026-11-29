from datetime import UTC
from statistics import median

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models
from ..auth import require_role
from ..config import get_settings
from ..db import get_session
from ..demo_clock import now_utc
from ..schemas import DashboardOut

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_session),
              _user: dict = Depends(require_role("admin"))):
    settings = get_settings()
    day = settings.demo_date.isoformat() if settings.demo_mode else func.date("now", "+3 hours")
    waiting_requests = db.scalar(select(func.count(models.BookingRequest.id)).where(
        models.BookingRequest.status.in_(models.OPEN_REQUEST_STATUSES))) or 0
    dropped = db.scalar(select(func.count(models.BookingRequest.id)).where(
        models.BookingRequest.status == models.RequestStatus.DECLINED)) or 0
    confirmed = db.scalars(select(models.BookingRequest).where(
        models.BookingRequest.confirmed_at.is_not(None))).all()
    confirm_minutes = [(row.confirmed_at - row.created_at).total_seconds() / 60
                       for row in confirmed if row.created_at and row.confirmed_at]
    tickets = db.scalars(select(models.QueueTicket).where(
        func.date(models.QueueTicket.issued_at, "+3 hours") == day)).all()
    waits = [(row.called_at - row.issued_at).total_seconds() / 60
             for row in tickets if row.called_at]
    completed = sum(row.status == models.TicketStatus.DONE for row in tickets)
    now_local = now_utc().astimezone(
        __import__("zoneinfo").ZoneInfo(settings.timezone))
    hours = max(1.0, now_local.hour + now_local.minute / 60)
    return DashboardOut(waiting_requests=waiting_requests,
                        median_minutes_to_confirm=median(confirm_minutes) if confirm_minutes else None,
                        dropped_requests=dropped,
                        median_wait_minutes=median(waits) if waits else None,
                        served_per_hour=completed / hours)
