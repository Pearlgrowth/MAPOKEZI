"""Headline metrics for the admin dashboard (README 5). Read-only.

Numbers the demo shows: waiting requests, median time to confirm, dropped requests
(slipped past the red SLA), median queue wait, patients served per hour.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..auth import require_role
from ..db import get_session
from ..schemas import DashboardOut

router = APIRouter(tags=["dashboard"])


def _median(values: list[float]) -> float | None:
    nums = sorted(v for v in values if v is not None)
    if not nums:
        return None
    mid = len(nums) // 2
    median = nums[mid] if len(nums) % 2 else (nums[mid - 1] + nums[mid]) / 2
    return round(median, 1)


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("admin")),
) -> DashboardOut:
    waiting = db.execute(text("SELECT count(*) FROM v_inbox")).scalar() or 0
    dropped = db.execute(
        text(
            "SELECT count(*) FROM v_inbox WHERE age_minutes >= "
            "(SELECT CAST(value AS INTEGER) FROM app_setting WHERE key = 'sla_red_minutes')"
        )
    ).scalar() or 0
    confirm_mins = db.execute(
        text(
            "SELECT (julianday(confirmed_at) - julianday(created_at)) * 1440 "
            "FROM booking_request WHERE confirmed_at IS NOT NULL AND confirmed_at >= created_at"
        )
    ).scalars().all()
    wait_mins = db.execute(
        text(
            "SELECT (julianday(called_at) - julianday(issued_at)) * 1440 FROM queue_ticket "
            "WHERE called_at IS NOT NULL AND date(issued_at, '+3 hours') = date('now', '+3 hours')"
        )
    ).scalars().all()
    done = db.execute(
        text(
            "SELECT count(*) FROM queue_ticket WHERE status = 'done' "
            "AND date(issued_at, '+3 hours') = date('now', '+3 hours')"
        )
    ).scalar() or 0
    hours = db.execute(
        text(
            "SELECT (julianday('now') - julianday(MIN(issued_at))) * 24 FROM queue_ticket "
            "WHERE date(issued_at, '+3 hours') = date('now', '+3 hours')"
        )
    ).scalar()
    served_per_hour = round(done / max(1.0, hours), 1) if done and hours else None

    return DashboardOut(
        waiting_requests=waiting,
        median_minutes_to_confirm=_median(list(confirm_mins)),
        dropped_requests=dropped,
        median_wait_minutes=_median(list(wait_mins)),
        served_per_hour=served_per_hour,
    )
