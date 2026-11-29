"""Booking inbox (Module A). Owner: Phidel (routes) + Evans (parser/danger services).

Pipeline (README 7.2): save raw -> danger safety net (offline) -> Claude parser
(online; None => needs_manual) -> staff confirm a slot -> confirmation SMS.
Nothing is ever booked or sent without a staff action.
"""
from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import write_audit
from ..auth import require_role
from ..db import get_session
from ..models import (
    OPEN_REQUEST_STATUSES,
    BookingRequest,
    Channel,
    Clinic,
    Language,
    Patient,
    RequestPriority,
    RequestStatus,
    Slot,
)
from ..phone import try_normalise_phone
from ..schemas import (
    ConfirmIn,
    DeclineIn,
    ParsedFields,
    RequestCreate,
    RequestDetail,
    RequestPatch,
    SlotOut,
)
from ..services import danger, parser, sms

log = logging.getLogger("mapokezi.inbox")
router = APIRouter(prefix="/requests", tags=["inbox"])

# A request can only be edited/confirmed/declined/reparsed while OPEN. Once it leaves
# OPEN_REQUEST_STATUSES (confirmed, checked_in, seen, no_show, declined) it is terminal
# for the inbox: guarding on it stops a confirmed slot being silently un-booked by a
# later reparse/decline, or a declined request being resurrected.


# --- helpers -----------------------------------------------------------------

def _safe_danger(raw_text: str | None) -> str:
    """Danger-word safety net (offline). Degrades to 'normal' until Evans wires it."""
    try:
        return danger.scan(raw_text or "")
    except NotImplementedError:
        log.warning("danger.scan not implemented yet; treating as normal")
        return "normal"


def _safe_parse(raw_text: str | None) -> dict[str, Any] | None:
    """Claude parser (online). Returns None when disabled/unreachable -> needs_manual."""
    try:
        nairobi_today = (datetime.now(UTC) + timedelta(hours=3)).date()  # relative dates resolve in Nairobi
        return parser.parse_request(raw_text or "", nairobi_today)
    except Exception as exc:  # never let a parser error stop intake
        log.warning("parser.parse_request failed: %s", exc)
        return None


def _combine(rule_level: str, urgency_hint: str | None) -> str:
    """Raise the danger level using Claude's urgency hint (README 14.5)."""
    try:
        return danger.combine(rule_level, urgency_hint)  # type: ignore[arg-type]
    except NotImplementedError:
        order = {"normal": 0, "check": 1, "urgent": 2}
        base = rule_level if rule_level in order else "normal"
        bump = {"possible": "check", "likely": "urgent"}.get(urgency_hint or "", "normal")
        return base if order[base] >= order[bump] else bump


def _overall_confidence(parsed: dict[str, Any]) -> float | None:
    vals = [v for v in (parsed.get("field_confidence") or {}).values() if isinstance(v, (int, float))]
    return min(vals) if vals else None


def _sla_thresholds(db: Session) -> tuple[int, int]:
    rows = {r["key"]: r["value"] for r in db.execute(text("SELECT key, value FROM app_setting")).mappings()}
    return int(rows.get("sla_amber_minutes", 60)), int(rows.get("sla_red_minutes", 120))


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _detail(db: Session, req: BookingRequest) -> RequestDetail:
    amber, red = _sla_thresholds(db)
    age = max(0, int((datetime.now(UTC) - _aware(req.created_at)).total_seconds() // 60))
    colour = "red" if age >= red else "amber" if age >= amber else "green"
    parsed = ParsedFields(**req.parsed_json) if req.parsed_json else None
    slot_out = None
    if req.slot is not None:
        clinic = db.get(Clinic, req.slot.clinic_id)
        slot_out = SlotOut(
            id=req.slot.id, clinic=clinic.code if clinic else "", doctor=req.slot.doctor or "",
            start_at=_aware(req.slot.start_at), end_at=_aware(req.slot.end_at),
        )
    return RequestDetail(
        id=req.id,
        channel=str(req.channel),
        raw_text=req.raw_text or "",
        status=str(req.status),  # type: ignore[arg-type]
        priority=str(req.priority),  # type: ignore[arg-type]
        age_minutes=age,
        sla_colour=colour,  # type: ignore[arg-type]
        created_at=_aware(req.created_at),
        parsed=parsed,
        slot=slot_out,
    )


def _get(db: Session, request_id: int) -> BookingRequest:
    req = db.get(BookingRequest, request_id)
    if req is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "request not found")
    return req


def _require_open(req: BookingRequest) -> None:
    if req.status not in OPEN_REQUEST_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, f"request is {req.status} and cannot change")


def _mark_duplicate(db: Session, req: BookingRequest, phone: str | None) -> None:
    """Group a repeat from the same phone within 24 h (README 7.1 #8). Never blocks."""
    if not phone:
        return
    prior = db.scalars(
        select(BookingRequest)
        .where(
            BookingRequest.from_phone == phone,
            BookingRequest.id != req.id,
            BookingRequest.status != RequestStatus.DECLINED,
            text("created_at >= strftime('%Y-%m-%dT%H:%M:%S','now','-24 hours')"),
        )
        .order_by(BookingRequest.created_at)
    ).first()
    if prior is not None:
        req.duplicate_of_id = prior.id


def intake(
    db: Session,
    *,
    channel: str,
    raw_text: str | None,
    from_phone: str | None,
    owner_staff_id: int | None = None,
) -> BookingRequest:
    """Shared intake used by POST /requests, the SMS webhook and simulate-sms."""
    phone = try_normalise_phone(from_phone)
    req = BookingRequest(
        channel=Channel(channel),
        raw_text=raw_text,
        from_phone=phone,
        owner_staff_id=owner_staff_id,
        status=RequestStatus.NEW,
        priority=RequestPriority.NORMAL,
    )
    db.add(req)
    db.flush()  # assign id

    level = _safe_danger(raw_text)
    parsed = _safe_parse(raw_text)
    if parsed is not None:
        req.parsed_json = parsed
        req.confidence = _overall_confidence(parsed)
        req.status = RequestStatus.DRAFTED
        level = _combine(level, parsed.get("urgency_hint"))
    else:
        req.status = RequestStatus.NEEDS_MANUAL

    if level not in ("normal", "check", "urgent"):  # defend against a bad service return
        level = "normal"
    req.priority = RequestPriority(level)
    if level == "urgent":  # pin for staff to call now (README 7.1 #6)
        req.status = RequestStatus.URGENT

    _mark_duplicate(db, req, phone)
    db.flush()
    write_audit(
        db,
        staff_id=owner_staff_id,
        action="create",
        entity="booking_request",
        entity_id=req.id,
        details={"channel": channel, "status": str(req.status), "priority": str(req.priority)},
    )
    return req


def _ensure_patient(db: Session, req: BookingRequest) -> Patient:
    """Create/attach a patient from the parsed+edited fields, so a confirm has a patient."""
    if req.patient_id is not None:
        patient = db.get(Patient, req.patient_id)
        if patient is not None:
            return patient
    parsed = req.parsed_json or {}
    name = (parsed.get("patient_name") or "Unknown").strip() or "Unknown"
    phone = try_normalise_phone(parsed.get("phone")) or req.from_phone
    lang = parsed.get("language")
    language = Language(lang) if lang in ("en", "sw") else Language.EN
    patient = Patient(full_name=name, phone=phone, language=language)
    db.add(patient)
    db.flush()
    req.patient_id = patient.id
    return patient


def _when_text(start_at: datetime) -> str:
    """Human time in Nairobi (UTC+3) for the confirmation SMS."""
    return _aware(start_at).astimezone(timezone(timedelta(hours=3))).strftime("%a %d %b, %H:%M")


# --- endpoints ---------------------------------------------------------------

@router.get("", response_model=list[RequestDetail])
def list_requests(
    status: str | None = None,
    priority: str | None = None,
    phone: str | None = None,
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("reception", "admin")),
) -> list[RequestDetail]:
    """Requests with age + SLA colour, urgent→check→oldest.

    No filters → the open inbox. A `phone` (and/or a terminal `status` like confirmed)
    queries the booking_request table directly, so check-in can find today's bookings.
    """
    stmt = select(BookingRequest)
    if phone is not None:
        norm = try_normalise_phone(phone)
        stmt = stmt.outerjoin(Patient, BookingRequest.patient_id == Patient.id).where(
            or_(BookingRequest.from_phone == norm, Patient.phone == norm)
        )
    if status is not None:
        stmt = stmt.where(BookingRequest.status == RequestStatus(status))
    elif phone is None:  # default view is the open inbox
        stmt = stmt.where(BookingRequest.status.in_(OPEN_REQUEST_STATUSES))
    if priority is not None:
        stmt = stmt.where(BookingRequest.priority == RequestPriority(priority))
    rank = {RequestPriority.URGENT: 0, RequestPriority.CHECK: 1, RequestPriority.NORMAL: 2}
    reqs = sorted(db.scalars(stmt).all(), key=lambda r: (rank.get(r.priority, 2), _aware(r.created_at)))
    return [_detail(db, r) for r in reqs]


@router.post("", response_model=RequestDetail, status_code=201)
def create_request(body: RequestCreate, db: Session = Depends(get_session)) -> RequestDetail:
    """Web form or receptionist-typed phone call."""
    req = intake(db, channel=body.channel, raw_text=body.raw_text, from_phone=body.phone)
    return _detail(db, req)


@router.get("/{request_id}", response_model=RequestDetail)
def get_request(
    request_id: int,
    db: Session = Depends(get_session),
    _staff: dict = Depends(require_role("reception", "admin")),
) -> RequestDetail:
    return _detail(db, _get(db, request_id))


@router.patch("/{request_id}", response_model=RequestDetail)
def patch_request(
    request_id: int,
    body: RequestPatch,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> RequestDetail:
    """Staff edit the parsed draft fields."""
    req = _get(db, request_id)
    _require_open(req)  # don't rewrite the draft of an already-booked/declined request
    before = req.parsed_json
    new_parsed = body.parsed.model_dump()
    req.parsed_json = new_parsed
    req.confidence = _overall_confidence(new_parsed)
    db.flush()
    write_audit(
        db,
        staff_id=staff["id"],
        action="update",
        entity="booking_request",
        entity_id=req.id,
        details={"before": before, "after": req.parsed_json},
    )
    return _detail(db, req)


@router.post("/{request_id}/reparse", response_model=RequestDetail)
def reparse(
    request_id: int,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> RequestDetail:
    req = _get(db, request_id)
    _require_open(req)  # never reparse a confirmed/declined request (would un-book the slot)
    parsed = _safe_parse(req.raw_text)
    if parsed is None:
        req.status = RequestStatus.NEEDS_MANUAL
    else:
        req.parsed_json = parsed
        req.confidence = _overall_confidence(parsed)
        if req.status == RequestStatus.NEEDS_MANUAL:
            req.status = RequestStatus.DRAFTED
    db.flush()
    write_audit(
        db,
        staff_id=staff["id"],
        action="update",
        entity="booking_request",
        entity_id=req.id,
        details={"reparse": True, "status": str(req.status)},
    )
    return _detail(db, req)


@router.post("/{request_id}/confirm", response_model=RequestDetail)
def confirm(
    request_id: int,
    body: ConfirmIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> RequestDetail:
    """Staff action: book a slot (double-booking blocked by the DB), then send SMS."""
    req = _get(db, request_id)
    _require_open(req)  # can't confirm an already-booked or declined request
    slot = db.get(Slot, body.slot_id)
    if slot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "slot not found")

    patient = _ensure_patient(db, req)
    before = {"status": str(req.status), "slot_id": req.slot_id}
    req.slot_id = slot.id
    req.status = RequestStatus.CONFIRMED
    req.confirmed_at = datetime.now(UTC)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "slot already booked") from None

    write_audit(
        db,
        staff_id=staff["id"],
        action="confirm",
        entity="booking_request",
        entity_id=req.id,
        details={"before": before, "after": {"status": "confirmed", "slot_id": slot.id}},
    )

    if patient.phone:
        clinic = db.get(Clinic, slot.clinic_id)
        message = sms.confirmation_text(
            str(patient.language), clinic.name if clinic else "the clinic", _when_text(slot.start_at)
        )
        sent = sms.send_sms(patient.phone, message)
        write_audit(
            db,
            staff_id=staff["id"],
            action="sms",
            entity="booking_request",
            entity_id=req.id,
            details={"sent": sent},
        )
    return _detail(db, req)


@router.post("/{request_id}/decline", response_model=RequestDetail)
def decline(
    request_id: int,
    body: DeclineIn,
    db: Session = Depends(get_session),
    staff: dict = Depends(require_role("reception", "admin")),
) -> RequestDetail:
    req = _get(db, request_id)
    _require_open(req)  # can't decline an already-booked request (would free the slot)
    before = str(req.status)
    req.status = RequestStatus.DECLINED
    req.decline_reason = body.reason
    db.flush()
    write_audit(
        db,
        staff_id=staff["id"],
        action="decline",
        entity="booking_request",
        entity_id=req.id,
        details={"before": before, "reason": body.reason},
    )
    return _detail(db, req)
