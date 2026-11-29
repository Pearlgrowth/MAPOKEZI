"""Transactional check-in and counter queue actions."""
from __future__ import annotations

from datetime import UTC, datetime

import yaml
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..audit import write_audit
from ..auth import require_role
from ..config import CONFIG_DIR, get_settings
from ..db import get_session
from ..demo_clock import now_utc
from ..phone import normalise_phone, try_normalise_phone
from ..schemas import CheckinIn, PriorityIn, RequestDetail, RequestSummary, TicketOut
from ..services.queue_engine import choose_next, wait_estimate
from ..ws import hub

router = APIRouter(prefix="/queue", tags=["queue"])
_checkin_staff = Depends(require_role("reception", "counter", "admin"))
_counter_staff = Depends(require_role("counter", "admin"))


def _queue_rules() -> dict:
    return yaml.safe_load((CONFIG_DIR / "queue.yaml").read_text(encoding="utf-8")) or {}


def _ticket_out(db: Session, ticket: models.QueueTicket) -> TicketOut:
    waiting = list(db.scalars(select(models.QueueTicket).where(
        models.QueueTicket.lane_id == ticket.lane_id,
        models.QueueTicket.status == models.TicketStatus.WAITING,
    ).order_by(models.QueueTicket.issued_at, models.QueueTicket.id)).all())
    position = next((i + 1 for i, row in enumerate(waiting) if row.id == ticket.id), None)
    counters = db.scalar(select(func.count(models.Counter.id)).where(
        models.Counter.lane_id == ticket.lane_id, models.Counter.is_open.is_(True))) or 0
    return TicketOut(id=ticket.id, display_code=ticket.display_code,
                     lane=ticket.lane.code, kind=str(ticket.kind), priority=str(ticket.priority),
                     status=str(ticket.status), position=position,
                     wait_estimate_minutes=(wait_estimate(position - 1, 10, counters) if position and counters else None),
                     counter=ticket.counter.name if ticket.counter else None)


async def _broadcast(lane_code: str) -> None:
    waiting_codes = []
    try:
        from ..db import SessionLocal
        with SessionLocal() as db:
            lane = db.scalar(select(models.QueueLane).where(models.QueueLane.code == lane_code))
            if lane:
                waiting_codes = list(db.scalars(select(models.QueueTicket.display_code).where(
                    models.QueueTicket.lane_id == lane.id,
                    models.QueueTicket.status == models.TicketStatus.WAITING,
                ).order_by(models.QueueTicket.issued_at).limit(8)).all())
    except Exception:
        waiting_codes = []
    await hub.broadcast({"lane": lane_code, "next_up": waiting_codes})


@router.post("/checkin", response_model=TicketOut, status_code=201)
async def checkin(body: CheckinIn, db: Session = Depends(get_session), user: dict = _checkin_staff):
    # SQLite's immediate write lock makes MAX(number)+1 atomic across workers;
    # the schema's lane/day unique index is the final concurrency guard.
    db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    lane = db.scalar(select(models.QueueLane).where(models.QueueLane.code == body.lane.upper()))
    if lane is None:
        raise HTTPException(404, "queue lane not found")
    patient = None
    booking = None
    kind = models.TicketKind.WALK_IN
    priority = models.TicketPriority.NORMAL
    if body.booking_request_id is not None:
        booking = db.get(models.BookingRequest, body.booking_request_id)
        if booking is None or booking.status != models.RequestStatus.CONFIRMED:
            raise HTTPException(409, "booking is not available for check-in")
        if booking.ticket:
            raise HTTPException(409, "booking already has a ticket")
        if booking.slot.clinic_id != lane.clinic_id:
            raise HTTPException(409, "booking belongs to a different lane")
        patient = booking.patient
        if patient is None:
            raise HTTPException(409, "booking has no linked patient")
        kind = models.TicketKind.BOOKED
        priority = {models.RequestPriority.URGENT: models.TicketPriority.URGENT,
                    models.RequestPriority.CHECK: models.TicketPriority.PRIORITY}.get(
                        booking.priority, models.TicketPriority.NORMAL)
    else:
        phone = try_normalise_phone(body.phone)
        if phone:
            patient = db.scalar(select(models.Patient).where(models.Patient.phone == phone))
        if patient is None and phone and body.walk_in_name:
            patient = models.Patient(full_name=body.walk_in_name.strip(), phone=phone)
            db.add(patient)
            db.flush()
        if patient is None and not body.walk_in_name:
            raise HTTPException(422, "walk-in name or a known phone is required")

    settings = get_settings()
    issued_at = now_utc()
    local_date = issued_at.astimezone(__import__("zoneinfo").ZoneInfo(settings.timezone)).date()
    max_number = db.scalar(select(func.max(models.QueueTicket.number)).where(
        models.QueueTicket.lane_id == lane.id,
        func.date(models.QueueTicket.issued_at, "+3 hours") == local_date.isoformat(),
    )) or 0
    ticket = models.QueueTicket(
        lane_id=lane.id, number=max_number + 1,
        display_code=models.ticket_display_code(lane.prefix, max_number + 1),
        patient_id=patient.id if patient else None,
        booking_request_id=booking.id if booking else None,
        kind=kind, priority=priority, status=models.TicketStatus.WAITING,
        issued_at=issued_at,
    )
    db.add(ticket)
    if booking:
        booking.status = models.RequestStatus.CHECKED_IN
        booking.updated_at = issued_at
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "check-in already exists or ticket number was allocated concurrently") from exc
    write_audit(db, staff_id=user["id"], action="checkin", entity="queue_ticket",
                entity_id=ticket.id, details={"lane": lane.code, "code": ticket.display_code,
                                              "booking_request_id": booking.id if booking else None})
    db.commit()
    output = _ticket_out(db, ticket)
    await _broadcast(lane.code)
    return output


@router.get("/bookings", response_model=list[RequestDetail])
def find_bookings(phone: str, db: Session = Depends(get_session), _user: dict = _checkin_staff):
    try:
        normalized = normalise_phone(phone)
    except ValueError as exc:
        raise HTTPException(422, "valid Kenyan mobile number is required") from exc
    bookings = db.scalars(select(models.BookingRequest).join(models.Patient).where(
        models.Patient.phone == normalized,
        models.BookingRequest.status == models.RequestStatus.CONFIRMED,
    ).order_by(models.BookingRequest.confirmed_at)).all()
    return [RequestDetail(
        id=row.id, channel=str(row.channel), raw_text=row.raw_text or "", status=str(row.status),
        priority=str(row.priority), age_minutes=0, sla_colour="green", created_at=row.created_at,
        parsed=row.parsed_json,
    ) for row in bookings]


@router.get("/{lane}", response_model=list[TicketOut])
def waiting_list(lane: str, db: Session = Depends(get_session), _user: dict = _checkin_staff):
    queue_lane = db.scalar(select(models.QueueLane).where(models.QueueLane.code == lane.upper()))
    if queue_lane is None:
        raise HTTPException(404, "queue lane not found")
    rows = db.scalars(select(models.QueueTicket).where(
        models.QueueTicket.lane_id == queue_lane.id,
        models.QueueTicket.status == models.TicketStatus.WAITING,
    ).order_by(models.QueueTicket.issued_at, models.QueueTicket.id)).all()
    return [_ticket_out(db, row) for row in rows]


@router.post("/counters/{counter_id}/call-next", response_model=TicketOut | None)
async def call_next(counter_id: int, db: Session = Depends(get_session), user: dict = _counter_staff):
    db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    counter = db.get(models.Counter, counter_id)
    if counter is None or not counter.is_open:
        raise HTTPException(404, "counter is not open")
    if db.scalar(select(models.QueueTicket.id).where(
            models.QueueTicket.counter_id == counter.id,
            models.QueueTicket.status.in_((models.TicketStatus.CALLED, models.TicketStatus.SERVING)))):
        raise HTTPException(409, "counter already has a patient")
    tickets = list(db.scalars(select(models.QueueTicket).where(
        models.QueueTicket.lane_id == counter.lane_id,
        models.QueueTicket.status == models.TicketStatus.WAITING,
    )).all())
    if not tickets:
        return None
    settings = _queue_rules()
    previous = list(db.scalars(select(models.QueueTicket).where(
        models.QueueTicket.lane_id == counter.lane_id,
        models.QueueTicket.called_at.is_not(None),
    ).order_by(models.QueueTicket.called_at.desc(), models.QueueTicket.id.desc()).limit(20)).all())
    calls_since_walkin = 0
    for row in previous:
        if row.kind == models.TicketKind.WALK_IN:
            break
        calls_since_walkin += 1
    queue = []
    for ticket in tickets:
        booking = ticket.booking_request
        queue.append({"id": ticket.id, "kind": str(ticket.kind), "priority": str(ticket.priority),
                      "status": str(ticket.status), "arrival_at": ticket.issued_at,
                      "slot_at": booking.slot.start_at if booking and booking.slot else None})
    selected = choose_next(queue, calls_since_walkin, now_utc(),
                           int(settings.get("walk_in_every_nth_call", 3)),
                           int(settings.get("booked_grace_minutes", 15)))
    if selected is None:
        return None
    ticket = db.get(models.QueueTicket, selected["id"])
    before = str(ticket.status)
    ticket.status = models.TicketStatus.CALLED
    ticket.counter_id = counter.id
    ticket.called_at = now_utc()
    write_audit(db, staff_id=user["id"], action="call", entity="queue_ticket",
                entity_id=ticket.id, details={"before": before, "after": "called", "counter_id": counter.id})
    db.commit()
    output = _ticket_out(db, ticket)
    await _broadcast(counter.lane.code)
    return output


def _mutate_ticket(ticket_id: int, db: Session, user: dict, action: str) -> models.QueueTicket:
    ticket = db.get(models.QueueTicket, ticket_id)
    if ticket is None:
        raise HTTPException(404, "ticket not found")
    before = {"status": str(ticket.status), "recall_count": ticket.recall_count}
    now = now_utc()
    if action == "recall":
        if ticket.status != models.TicketStatus.CALLED:
            raise HTTPException(409, "only called tickets can be recalled")
        limit = int(_queue_rules().get("max_recalls", 3))
        ticket.recall_count += 1
        if ticket.recall_count > limit:
            ticket.status = models.TicketStatus.NO_SHOW
        else:
            ticket.called_at = now
    elif action == "skip":
        if ticket.status != models.TicketStatus.CALLED:
            raise HTTPException(409, "only called tickets can be skipped")
        ticket.status = models.TicketStatus.WAITING
        ticket.counter_id = None
    elif action == "start":
        if ticket.status != models.TicketStatus.CALLED:
            raise HTTPException(409, "only called tickets can start service")
        ticket.status = models.TicketStatus.SERVING
        ticket.served_at = now
    elif action == "done":
        if ticket.status != models.TicketStatus.SERVING:
            raise HTTPException(409, "only serving tickets can be completed")
        ticket.status = models.TicketStatus.DONE
        ticket.done_at = now
    write_audit(db, staff_id=user["id"], action=action, entity="queue_ticket",
                entity_id=ticket.id, details={"before": before, "after": {"status": str(ticket.status), "recall_count": ticket.recall_count}})
    db.flush()
    return ticket


@router.post("/tickets/{ticket_id}/recall", response_model=TicketOut)
async def recall(ticket_id: int, db: Session = Depends(get_session), user: dict = _counter_staff):
    ticket = _mutate_ticket(ticket_id, db, user, "recall")
    db.commit()
    result = _ticket_out(db, ticket)
    await _broadcast(ticket.lane.code)
    return result


@router.post("/tickets/{ticket_id}/skip", response_model=TicketOut)
async def skip(ticket_id: int, db: Session = Depends(get_session), user: dict = _counter_staff):
    ticket = _mutate_ticket(ticket_id, db, user, "skip")
    db.commit()
    result = _ticket_out(db, ticket)
    await _broadcast(ticket.lane.code)
    return result


@router.post("/tickets/{ticket_id}/start", response_model=TicketOut)
async def start(ticket_id: int, db: Session = Depends(get_session), user: dict = _counter_staff):
    ticket = _mutate_ticket(ticket_id, db, user, "start")
    db.commit()
    result = _ticket_out(db, ticket)
    await _broadcast(ticket.lane.code)
    return result


@router.post("/tickets/{ticket_id}/done", response_model=TicketOut)
async def done(ticket_id: int, db: Session = Depends(get_session), user: dict = _counter_staff):
    ticket = _mutate_ticket(ticket_id, db, user, "done")
    db.commit()
    result = _ticket_out(db, ticket)
    await _broadcast(ticket.lane.code)
    return result


@router.patch("/tickets/{ticket_id}/priority", response_model=TicketOut)
async def set_priority(ticket_id: int, body: PriorityIn, db: Session = Depends(get_session),
                       user: dict = Depends(require_role("reception", "nurse", "admin"))):
    ticket = db.get(models.QueueTicket, ticket_id)
    if ticket is None:
        raise HTTPException(404, "ticket not found")
    before = str(ticket.priority)
    ticket.priority = models.TicketPriority(body.priority)
    write_audit(db, staff_id=user["id"], action="priority", entity="queue_ticket",
                entity_id=ticket.id, details={"before": before, "after": body.priority})
    db.commit()
    result = _ticket_out(db, ticket)
    await _broadcast(ticket.lane.code)
    return result
