"""Staff-reviewed booking inbox backed by the production database."""
from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..audit import write_audit
from ..auth import require_role
from ..config import get_settings
from ..db import get_session
from ..demo_clock import now_utc
from ..phone import try_normalise_phone
from ..schemas import (ConfirmIn, DeclineIn, ParsedFields, RequestCreate, RequestDetail,
                       RequestPatch, RequestSummary)
from ..services import danger, parser, sla

router = APIRouter(prefix="/requests", tags=["inbox"])
_staff = Depends(require_role("reception", "admin"))


def _today() -> date:
    settings = get_settings()
    return settings.demo_date if settings.demo_mode else datetime.now(ZoneInfo(settings.timezone)).date()


def _summary(row: models.BookingRequest) -> RequestSummary:
    created = row.created_at or now_utc()
    age = max(0, int((now_utc() - created.astimezone(UTC)).total_seconds() // 60))
    return RequestSummary(id=row.id, channel=str(row.channel), raw_text=row.raw_text or "",
                          status=str(row.status), priority=str(row.priority), age_minutes=age,
                          sla_colour=sla.sla_colour(age), created_at=created)


def _detail(row: models.BookingRequest) -> RequestDetail:
    parsed = row.parsed_json
    return RequestDetail(**_summary(row).model_dump(), parsed=parsed)


def _scan(text: str) -> str:
    try:
        return danger.scan(text)
    except Exception:
        return "check"


def _pipeline(db: Session, *, text: str, channel: str, source_phone: str | None,
              actor_id: int | None) -> models.BookingRequest:
    normalized = try_normalise_phone(source_phone)
    if normalized:
        since = now_utc() - timedelta(hours=24)
        duplicate = db.scalar(select(models.BookingRequest).where(
            models.BookingRequest.from_phone == normalized,
            models.BookingRequest.raw_text == text,
            models.BookingRequest.created_at >= since,
        ).order_by(models.BookingRequest.id.desc()))
        if duplicate:
            return duplicate
    level = _scan(text)
    drafted = parser.parse_request(text, _today())
    manual = drafted is None
    if manual:
        drafted = parser.parse_request_regex(text, _today())
    if normalized and not drafted.get("phone"):
        drafted["phone"] = normalized
    priority = {"urgent": models.RequestPriority.URGENT,
                "check": models.RequestPriority.CHECK}.get(level, models.RequestPriority.NORMAL)
    status = (models.RequestStatus.URGENT if level == "urgent" else
              models.RequestStatus.NEEDS_MANUAL if manual or level == "check" else
              models.RequestStatus.DRAFTED)
    patient = None
    phone = try_normalise_phone(drafted.get("phone")) or normalized
    if phone:
        patient = db.scalar(select(models.Patient).where(models.Patient.phone == phone))
    if patient is None and phone and drafted.get("patient_name"):
        patient = models.Patient(full_name=drafted["patient_name"], phone=phone,
                                  language="sw" if drafted.get("language") == "sw" else "en")
        db.add(patient)
        db.flush()
    row = models.BookingRequest(
        patient_id=patient.id if patient else None, channel=channel,
        from_phone=normalized, raw_text=text, parsed_json=drafted,
        confidence=min(drafted.get("field_confidence", {}).values(), default=None),
        priority=priority, status=status, owner_staff_id=actor_id,
        created_at=now_utc(), updated_at=now_utc(),
    )
    db.add(row)
    db.flush()
    write_audit(db, staff_id=actor_id, action="create", entity="booking_request",
                entity_id=row.id, details={"channel": channel, "priority": str(priority), "status": str(status)})
    db.flush()
    return row


@router.get("", response_model=list[RequestSummary])
def list_requests(status: str | None = None, priority: str | None = None,
                  db: Session = Depends(get_session), _user: dict = _staff):
    query = select(models.BookingRequest).where(models.BookingRequest.status.in_(models.OPEN_REQUEST_STATUSES))
    if status:
        query = query.where(models.BookingRequest.status == status)
    if priority:
        query = query.where(models.BookingRequest.priority == priority)
    rows = list(db.scalars(query).all())
    rows.sort(key=lambda r: ({"urgent": 0, "check": 1}.get(str(r.priority), 2), r.created_at, r.id))
    return [_summary(row) for row in rows]


@router.post("", response_model=RequestDetail, status_code=201)
def create_request(body: RequestCreate, db: Session = Depends(get_session),
                   user: dict = _staff):
    row = _pipeline(db, text=body.raw_text, channel=body.channel,
                    source_phone=body.phone, actor_id=user["id"])
    return _detail(row)


@router.get("/{request_id}", response_model=RequestDetail)
def get_request(request_id: int, db: Session = Depends(get_session), _user: dict = _staff):
    row = db.get(models.BookingRequest, request_id)
    if row is None:
        raise HTTPException(404, "request not found")
    return _detail(row)


@router.patch("/{request_id}", response_model=RequestDetail)
def patch_request(request_id: int, body: RequestPatch,
                  db: Session = Depends(get_session), user: dict = _staff):
    row = db.get(models.BookingRequest, request_id)
    if row is None:
        raise HTTPException(404, "request not found")
    before = row.parsed_json
    row.parsed_json = body.parsed.model_dump()
    row.owner_staff_id = user["id"]
    if row.status in (models.RequestStatus.NEEDS_MANUAL, models.RequestStatus.NEW):
        row.status = models.RequestStatus.DRAFTED
    write_audit(db, staff_id=user["id"], action="update", entity="booking_request",
                entity_id=row.id, details={"before": before, "after": row.parsed_json})
    db.flush()
    return _detail(row)


@router.post("/{request_id}/reparse", response_model=RequestDetail)
def reparse(request_id: int, db: Session = Depends(get_session), user: dict = _staff):
    row = db.get(models.BookingRequest, request_id)
    if row is None:
        raise HTTPException(404, "request not found")
    old = row.parsed_json
    drafted = parser.parse_request(row.raw_text or "", _today())
    if drafted is None:
        row.status = models.RequestStatus.NEEDS_MANUAL
        drafted = parser.parse_request_regex(row.raw_text or "", _today())
    else:
        row.status = models.RequestStatus.DRAFTED
    row.parsed_json = drafted
    row.priority = models.RequestPriority(_scan(row.raw_text or ""))
    row.owner_staff_id = user["id"]
    write_audit(db, staff_id=user["id"], action="reparse", entity="booking_request",
                entity_id=row.id, details={"before": old, "after": drafted})
    db.flush()
    return _detail(row)


@router.post("/{request_id}/confirm", response_model=RequestDetail)
def confirm(request_id: int, body: ConfirmIn, db: Session = Depends(get_session),
            user: dict = _staff):
    row = db.get(models.BookingRequest, request_id)
    slot = db.get(models.Slot, body.slot_id)
    if row is None:
        raise HTTPException(404, "request not found")
    if row.status not in models.OPEN_REQUEST_STATUSES:
        raise HTTPException(409, "request is no longer open")
    if slot is None or slot.is_booked:
        raise HTTPException(409, "slot is unavailable")
    parsed = row.parsed_json or {}
    clinic = db.scalar(select(models.Clinic).where(models.Clinic.id == slot.clinic_id))
    if parsed.get("service") and clinic and parsed["service"] != clinic.code:
        raise HTTPException(409, "slot does not match selected service")
    patient = db.get(models.Patient, row.patient_id) if row.patient_id else None
    phone = try_normalise_phone(parsed.get("phone") or row.from_phone)
    if patient is None and phone:
        patient = db.scalar(select(models.Patient).where(models.Patient.phone == phone))
    if patient is None and phone and parsed.get("patient_name"):
        patient = models.Patient(full_name=parsed["patient_name"], phone=phone,
                                 language="sw" if parsed.get("language") == "sw" else "en")
        db.add(patient)
        db.flush()
    if patient is None:
        raise HTTPException(422, "staff must provide a patient name and phone before confirmation")
    before = {"status": str(row.status), "slot_id": row.slot_id}
    row.patient_id = patient.id
    row.slot_id = slot.id
    row.status = models.RequestStatus.CONFIRMED
    row.owner_staff_id = user["id"]
    row.confirmed_at = now_utc()
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "slot is already booked") from exc
    write_audit(db, staff_id=user["id"], action="confirm", entity="booking_request",
                entity_id=row.id, details={"before": before, "after": {"status": "confirmed", "slot_id": slot.id}})
    db.flush()
    from ..services.sms import confirmation_text, send_sms
    settings = get_settings()
    if settings.sms_enabled and phone:
        send_sms(phone, confirmation_text(patient.language, clinic.name if clinic else "clinic",
                                          slot.start_at.astimezone(ZoneInfo(settings.timezone)).strftime("%d %b %H:%M")))
    return _detail(row)


@router.post("/{request_id}/decline", response_model=RequestDetail)
def decline(request_id: int, body: DeclineIn, db: Session = Depends(get_session),
            user: dict = _staff):
    row = db.get(models.BookingRequest, request_id)
    if row is None:
        raise HTTPException(404, "request not found")
    reason = body.reason.strip()
    if not reason:
        raise HTTPException(422, "decline reason is required")
    before = str(row.status)
    row.status = models.RequestStatus.DECLINED
    row.decline_reason = reason
    row.owner_staff_id = user["id"]
    write_audit(db, staff_id=user["id"], action="decline", entity="booking_request",
                entity_id=row.id, details={"before": before, "after": "declined", "reason": reason})
    db.flush()
    return _detail(row)
