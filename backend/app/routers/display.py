"""Public waiting-room board. Ticket codes ONLY - never names or phones (README 15).

No auth: it is shown on the waiting-room TV on the hospital LAN. The query selects
display_code and counter name only, so no patient field can leak.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..db import get_session
from ..schemas import DisplayOut

router = APIRouter(tags=["display"])


@router.get("/display", response_model=DisplayOut)
def display(db: Session = Depends(get_session)) -> DisplayOut:
    now_serving = db.execute(
        text(
            "SELECT t.display_code AS code, c.name AS counter, t.called_at AS called_at "
            "FROM queue_ticket t JOIN counter c ON c.id = t.counter_id "
            "WHERE t.status IN ('called', 'serving') "
            "  AND date(t.issued_at, '+3 hours') = date('now', '+3 hours') "
            "ORDER BY t.called_at DESC"
        )
    ).mappings().all()
    next_up = db.execute(
        text(
            "SELECT display_code FROM queue_ticket "
            "WHERE status = 'waiting' AND date(issued_at, '+3 hours') = date('now', '+3 hours') "
            "ORDER BY issued_at LIMIT 5"
        )
    ).scalars().all()
    return DisplayOut(
        now_serving=[{"code": r["code"], "counter": r["counter"], "called_at": r["called_at"]} for r in now_serving],
        next_up=list(next_up),
    )
