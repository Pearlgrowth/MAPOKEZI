"""Check-in queue (Module B). Owner: Phidel (routes) + Evans (services.queue_engine).

Every mutation writes an audit entry and broadcasts a "queue_changed" event so every
screen refreshes (README 8.1 #9). Ordering follows README 8.3 + config/queue.yaml;
Evans's pure queue_engine is used when ready, with a DB-aware fallback until then.
"""
from __future__ import annotations

import logging
import math
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import require_role
from ..config import load_rules
from ..db import get_session
from ..models import (
    BookingRequest,
    Counter,
    Patient,
    QueueLane,
    QueueTicket,
    RequestStatus,
    TicketKind,
    TicketPriority,
    TicketStatus,
    ticket_display_code,
)
from ..phone import try_normalise_phone
from ..schemas import CheckinIn, CounterOut, PriorityIn, TicketOut
from ..services import queue_engine
from ..ws import hub

log = logging.getLogger("mapokezi.queue")
router = APIRouter(prefix="/queue", tags=["queue"])


def _cfg() -> dict:
    try:
        return load_rules("queue")
    except FileNotFoundError:
        return {}


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


# --- shaping -----------------------------------------------------------------

def _ticket_out(t: QueueTicket, lane_code: str, position: int | None = None, wait: int | None = None) -> TicketOut:
    return TicketOut(
        id=t.id,
        display_code=t.display_code,
        lane=lane_code,
        kind=str(t.kind),  # type: ignore[arg-type]
        priority=str(t.priority),  # type: ignore[arg-type]
        status=str(t.status),  # type: ignore[arg-type]
        position=position,
        wait_estimate_minutes=wait,
        counter=t.counter.name if t.counter else None,
        recall_count=t.recall_count,
    )


def _lane(db: Session, code: str) -> QueueLane:
    lane = db.scalars(select(QueueLane).where(QueueLane.code == code)).first()
    if lane is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lane not found")
    return lane


def _ticket(db: Session, ticket_id: int) -> QueueTicket:
    t = db.get(QueueTicket, ticket_id)
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "ticket not found")
    return t


async def _changed(lane_code: str) -> None:
    await hub.broadcast({"type": "queue_changed", "lane": lane_code})


# --- queue state helpers (today, Nairobi) ------------------------------------

def _next_number(db: Session, lane_id: int) -> int:
    return int(
        db.execute(
            text(
                "SELECT COALESCE(MAX(number), 0) + 1 FROM queue_ticket "
                "WHERE lane_id = :l AND date(issued_at, '+3 hours') = date('now', '+3 hours')"
            ),
            {"l": lane_id},
        ).scalar()
        or 1
    )


def _waiting(db: Session, lane_id: int) -> list[QueueTicket]:
    return list(
        db.scalars(
            select(QueueTicket)
            .where(
                QueueTicket.lane_id == lane_id,
                QueueTicket.status == TicketStatus.WAITING,
                text("date(issued_at, '+3 hours') = date('now', '+3 hours')"),
            )
            .order_by(QueueTicket.issued_at, QueueTicket.id)
        )
    )


def _calls_since_walk_in(db: Session, lane_id: int) -> int:
    kinds = db.execute(
        text(
            "SELECT kind FROM queue_ticket WHERE lane_id = :l AND called_at IS NOT NULL "
            "AND date(issued_at, '+3 hours') = date('now', '+3 hours') ORDER BY called_at DESC"
        ),
        {"l": lane_id},
    ).scalars().all()
    count = 0
    for kind in kinds:
        if kind == TicketKind.WALK_IN.value:
            break
        count += 1
    return count


def _slot_started_within(t: QueueTicket, now: datetime, grace_min: int) -> bool:
    req = t.booking_request
    if req is None or req.slot is None:
        return False
    start = req.slot.start_at
    start = start if start.tzinfo else start.replace(tzinfo=UTC)
    return start <= now + timedelta(minutes=grace_min)


def _pick_next(db: Session, lane_id: int) -> QueueTicket | None:
    """README 8.3: urgent → anti-starvation walk-in → priority → booked-in-grace → oldest walk-in."""
    waiting = _waiting(db, lane_id)
    if not waiting:
        return None
    cfg = _cfg()
    nth = int(cfg.get("walk_in_every_nth_call", 3))
    grace = int(cfg.get("booked_grace_minutes", 15))
    now = _now()
    calls_since_walk_in = _calls_since_walk_in(db, lane_id)  # lane-constant within this call

    # Evans's pure engine first; if it is not implemented OR returns nothing for a
    # non-empty queue, fall through to the DB-aware rule below (never skip a waiting queue).
    # It reads issued_at (ordering) and slot_start_at (booked-due), so pass the full shape.
    def _engine_dict(t: QueueTicket) -> dict:
        slot = t.booking_request.slot if t.booking_request and t.booking_request.slot else None
        return {
            "id": t.id, "kind": str(t.kind), "priority": str(t.priority),
            "issued_at": _aware(t.issued_at),
            "slot_start_at": _aware(slot.start_at) if slot else None,
        }

    try:
        chosen = queue_engine.choose_next([_engine_dict(t) for t in waiting], calls_since_walk_in, now)
        if chosen is not None:
            return db.get(QueueTicket, chosen["id"])
    except NotImplementedError:
        pass

    def oldest(items: list[QueueTicket]) -> QueueTicket:
        return min(items, key=lambda t: (t.issued_at, t.id))

    urgents = [t for t in waiting if t.priority == TicketPriority.URGENT]
    if urgents:
        return oldest(urgents)

    walk_ins = [t for t in waiting if t.kind == TicketKind.WALK_IN]
    if walk_ins and calls_since_walk_in >= nth - 1:
        return oldest(walk_ins)

    priorities = [t for t in waiting if t.priority == TicketPriority.PRIORITY]
    if priorities:
        return oldest(priorities)

    booked = [t for t in waiting if t.kind == TicketKind.BOOKED and _slot_started_within(t, now, grace)]
    if booked:
        return min(booked, key=lambda t: t.booking_request.slot.start_at)  # type: ignore[union-attr]

    if walk_ins:
        return oldest(walk_ins)
    return oldest(waiting)


def _lane_metrics(db: Session, lane_id: int) -> tuple[float | None, int]:
    """Lane-constant inputs for the wait estimate: (median service minutes, open counters)."""
    row = db.execute(
        text("SELECT median_service_minutes, open_counters FROM v_queue_metrics WHERE lane_id = :l"),
        {"l": lane_id},
    ).mappings().first()
    median = row["median_service_minutes"] if row else None
    open_counters = max(1, int((row["open_counters"] if row else 1) or 1))
    return (float(median) if median is not None else None), open_counters


def _estimate(position: int, median: float | None, open_counters: int) -> int | None:
    if median is None:
        return None
    try:
        return queue_engine.wait_estimate(position, median, open_counters)
    except NotImplementedError:
        return math.ceil(position * median / open_counters)


# --- endpoints ---------------------------------------------------------------

@router.post("/checkin", response_model=TicketOut, status_code=201)
async def checkin(
    body: CheckinIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> TicketOut:
    """Issue a ticket for a confirmed booking or a walk-in. One click (README 8.1 #1)."""
    lane = _lane(db, body.lane)
    patient_id: int | None = None
    booking_id: int | None = None
    kind = TicketKind.WALK_IN

    if body.booking_request_id is not None:
        req = db.get(BookingRequest, body.booking_request_id)
        if req is None or req.status not in (RequestStatus.CONFIRMED,):
            raise HTTPException(status.HTTP_409_CONFLICT, "booking is not confirmed")
        kind, patient_id, booking_id = TicketKind.BOOKED, req.patient_id, req.id
        req.status = RequestStatus.CHECKED_IN
    elif body.phone is not None:
        phone = try_normalise_phone(body.phone)
        req = db.scalars(
            select(BookingRequest)
            .join(Patient, BookingRequest.patient_id == Patient.id)
            .where(Patient.phone == phone, BookingRequest.status == RequestStatus.CONFIRMED)
        ).first()
        if req is not None:
            kind, patient_id, booking_id = TicketKind.BOOKED, req.patient_id, req.id
            req.status = RequestStatus.CHECKED_IN
        elif body.walk_in_name:
            patient = Patient(full_name=body.walk_in_name, phone=phone)
            db.add(patient)
            db.flush()
            patient_id = patient.id
    elif body.walk_in_name:
        patient = Patient(full_name=body.walk_in_name)
        db.add(patient)
        db.flush()
        patient_id = patient.id

    number = _next_number(db, lane.id)
    ticket = QueueTicket(
        lane_id=lane.id,
        number=number,
        display_code=ticket_display_code(lane.prefix, number),
        patient_id=patient_id,
        booking_request_id=booking_id,
        kind=kind,
    )
    db.add(ticket)
    try:
        db.flush()  # ux_ticket_lane_number_day / ux_ticket_booking guard races + double check-in
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "already checked in or ticket number clash") from None
    write_audit(
        db,
        staff_id=staff["id"],
        action="create",
        entity="queue_ticket",
        entity_id=ticket.id,
        details={"lane": lane.code, "kind": str(kind), "display_code": ticket.display_code},
    )
    if booking_id is not None:  # the booking moved confirmed -> checked_in: audit that update too
        write_audit(
            db,
            staff_id=staff["id"],
            action="update",
            entity="booking_request",
            entity_id=booking_id,
            details={"before": "confirmed", "after": "checked_in", "ticket": ticket.display_code},
        )
    db.commit()
    await _changed(lane.code)
    return _ticket_out(ticket, lane.code)


# NOTE: this must be registered BEFORE "/{lane}" or "/queue/counters" would match it.
@router.get("/counters", response_model=list[CounterOut])
def list_counters(
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("reception", "counter", "nurse", "admin")),
) -> list[CounterOut]:
    rows = db.execute(
        select(Counter, QueueLane.code).join(QueueLane, Counter.lane_id == QueueLane.id).order_by(Counter.id)
    ).all()
    return [CounterOut(id=c.id, name=c.name, lane=code, is_open=c.is_open) for c, code in rows]


@router.get("/{lane}", response_model=list[TicketOut])
def waiting_list(
    lane: str,
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("reception", "counter", "admin")),
) -> list[TicketOut]:
    lane_row = _lane(db, lane)
    rows = db.execute(
        text(
            "SELECT id, display_code, kind, priority, recall_count, position FROM v_queue_waiting "
            "WHERE lane_id = :l ORDER BY position"
        ),
        {"l": lane_row.id},
    ).mappings().all()
    median, open_counters = _lane_metrics(db, lane_row.id)  # fetched once, not per ticket
    # The view only holds waiting tickets, so status is 'waiting' and counter is None;
    # build straight from the view rows — no per-ticket re-fetch.
    waiting = [
        TicketOut(
            id=row["id"], display_code=row["display_code"], lane=lane,
            kind=row["kind"], priority=row["priority"], status="waiting",
            position=row["position"], wait_estimate_minutes=_estimate(row["position"], median, open_counters),
            counter=None, recall_count=row["recall_count"],
        )
        for row in rows
    ]
    # Today's called/serving tickets follow, with their room: the counter screen finds the
    # ticket it is working on here (frontend Counter.tsx filters by status + counter).
    active = db.scalars(
        select(QueueTicket)
        .where(
            QueueTicket.lane_id == lane_row.id,
            QueueTicket.status.in_([TicketStatus.CALLED, TicketStatus.SERVING]),
            text("date(issued_at, '+3 hours') = date('now', '+3 hours')"),
        )
        .order_by(QueueTicket.called_at, QueueTicket.id)
    ).all()
    return waiting + [_ticket_out(t, lane) for t in active]


@router.post("/counters/{counter_id}/call-next", response_model=TicketOut | None)
async def call_next(
    counter_id: int,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("counter", "admin")),
) -> TicketOut | None:
    counter = db.get(Counter, counter_id)
    if counter is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "counter not found")
    if not counter.is_open:
        raise HTTPException(status.HTTP_409_CONFLICT, "counter is closed")
    busy = db.scalars(
        select(QueueTicket).where(
            QueueTicket.counter_id == counter.id,
            QueueTicket.status.in_((TicketStatus.CALLED, TicketStatus.SERVING)),
        )
    ).first()
    if busy is not None:  # finish or skip the current ticket before calling the next
        raise HTTPException(status.HTTP_409_CONFLICT, "counter already has a ticket in progress")
    ticket = _pick_next(db, counter.lane_id)
    if ticket is None:
        return None
    ticket.status = TicketStatus.CALLED
    ticket.counter_id = counter.id
    ticket.called_at = _now()
    db.flush()
    write_audit(db, staff_id=staff["id"], action="call", entity="queue_ticket", entity_id=ticket.id,
                details={"counter": counter.name, "display_code": ticket.display_code})
    db.commit()
    await _changed(counter.lane.code)
    return _ticket_out(ticket, counter.lane.code)


@router.post("/tickets/{ticket_id}/recall", response_model=TicketOut)
async def recall(
    ticket_id: int,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("counter", "admin")),
) -> TicketOut:
    t = _ticket(db, ticket_id)
    max_recalls = int(_cfg().get("max_recalls", 3))
    t.recall_count += 1
    action = "recall"
    if t.recall_count >= max_recalls:  # README 8.1: after max_recalls with no answer -> no_show
        t.status = TicketStatus.NO_SHOW
        action = "no_show"
    t.called_at = _now()
    db.flush()
    write_audit(db, staff_id=staff["id"], action=action, entity="queue_ticket", entity_id=t.id,
                details={"recall_count": t.recall_count})
    db.commit()
    await _changed(t.lane.code)
    return _ticket_out(t, t.lane.code)


@router.post("/tickets/{ticket_id}/skip", response_model=TicketOut)
async def skip(
    ticket_id: int,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("counter", "admin")),
) -> TicketOut:
    t = _ticket(db, ticket_id)
    t.status = TicketStatus.WAITING
    t.counter_id = None
    t.called_at = None  # the interrupted call must not count toward metrics or anti-starvation
    db.flush()
    write_audit(db, staff_id=staff["id"], action="skip", entity="queue_ticket", entity_id=t.id)
    db.commit()
    await _changed(t.lane.code)
    return _ticket_out(t, t.lane.code)


@router.post("/tickets/{ticket_id}/start", response_model=TicketOut)
async def start(
    ticket_id: int,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("counter", "admin")),
) -> TicketOut:
    t = _ticket(db, ticket_id)
    t.status = TicketStatus.SERVING
    t.served_at = _now()
    db.flush()
    write_audit(db, staff_id=staff["id"], action="start", entity="queue_ticket", entity_id=t.id)
    db.commit()
    await _changed(t.lane.code)
    return _ticket_out(t, t.lane.code)


@router.post("/tickets/{ticket_id}/done", response_model=TicketOut)
async def done(
    ticket_id: int,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("counter", "admin")),
) -> TicketOut:
    t = _ticket(db, ticket_id)
    t.status = TicketStatus.DONE
    t.done_at = _now()
    if t.served_at is None:  # schema requires served_at for done
        t.served_at = t.done_at
    db.flush()
    write_audit(db, staff_id=staff["id"], action="done", entity="queue_ticket", entity_id=t.id)
    db.commit()
    await _changed(t.lane.code)
    return _ticket_out(t, t.lane.code)


@router.patch("/tickets/{ticket_id}/priority", response_model=TicketOut)
async def set_priority(
    ticket_id: int,
    body: PriorityIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> TicketOut:
    t = _ticket(db, ticket_id)
    before = str(t.priority)
    t.priority = TicketPriority(body.priority)
    db.flush()
    write_audit(db, staff_id=staff["id"], action="update", entity="queue_ticket", entity_id=t.id,
                details={"before": before, "after": body.priority})
    db.commit()
    await _changed(t.lane.code)
    return _ticket_out(t, t.lane.code)
