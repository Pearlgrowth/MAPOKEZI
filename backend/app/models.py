"""SQLAlchemy 2.0 models for the CORE tables (README section 12). Owner: Solomon.

Thin skeleton: columns only. Constraints and indexes are TODOs below.
Stretch tables (LAB_TEST, TEST_EVENT, CAMP, CAMP_REFERRAL, CALL_ATTEMPT, FACILITY,
TRANSFER) are added only after the scope gate.
"""
from datetime import date, datetime

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base

# TODO(solomon): indexes on booking_request(status, created_at), patient(phone),
#   queue_ticket(lane_id, status, issued_at).
# TODO(solomon): partial unique index: one CONFIRMED booking_request per slot_id.
# TODO(solomon): unique ticket number per lane per day. SQLite does not allow
#   expressions in a table UNIQUE(...) constraint; use
#   CREATE UNIQUE INDEX ... ON queue_ticket(lane_id, number, date(issued_at)).
# TODO(solomon): AUDIT_LOG insert-only (no update/delete in code; consider a trigger).
# Rule: NO result values are stored anywhere.


def _now() -> datetime:
    return datetime.utcnow()


class Staff(Base):
    __tablename__ = "staff"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))  # reception, counter, nurse, lab, admin
    pin_hash: Mapped[str] = mapped_column(String(200))


class Patient(Base):
    __tablename__ = "patient"
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(160))
    phone: Mapped[str] = mapped_column(String(16))  # E.164
    dob: Mapped[date | None]
    language: Mapped[str] = mapped_column(String(5), default="en")  # en | sw
    created_at: Mapped[datetime] = mapped_column(default=_now)


class Clinic(Base):
    __tablename__ = "clinic"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)  # GOPD, DIAB, HTN, ANC
    name: Mapped[str] = mapped_column(String(120))


class Slot(Base):
    __tablename__ = "slot"
    id: Mapped[int] = mapped_column(primary_key=True)
    clinic_id: Mapped[int] = mapped_column(ForeignKey("clinic.id"))
    doctor: Mapped[str] = mapped_column(String(120))
    start_at: Mapped[datetime]
    end_at: Mapped[datetime]
    is_booked: Mapped[bool] = mapped_column(default=False)


class BookingRequest(Base):
    __tablename__ = "booking_request"
    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patient.id"))
    channel: Mapped[str] = mapped_column(String(12))  # sms, web, phone, simulated, camp, transfer
    raw_text: Mapped[str] = mapped_column(Text)
    parsed_json: Mapped[dict | None] = mapped_column(JSON)
    confidence: Mapped[float | None]
    priority: Mapped[str] = mapped_column(String(8), default="normal")  # normal, check, urgent
    status: Mapped[str] = mapped_column(String(14), default="new")
    # new, urgent, drafted, needs_manual, confirmed, declined, checked_in, no_show, seen
    owner_staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    slot_id: Mapped[int | None] = mapped_column(ForeignKey("slot.id"))
    created_at: Mapped[datetime] = mapped_column(default=_now)
    confirmed_at: Mapped[datetime | None]


class QueueLane(Base):
    __tablename__ = "queue_lane"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)
    prefix: Mapped[str] = mapped_column(String(2))  # A, D, H, M
    name: Mapped[str] = mapped_column(String(120))


class Counter(Base):
    __tablename__ = "counter"
    id: Mapped[int] = mapped_column(primary_key=True)
    lane_id: Mapped[int] = mapped_column(ForeignKey("queue_lane.id"))
    name: Mapped[str] = mapped_column(String(60))  # "Room 3"
    is_open: Mapped[bool] = mapped_column(default=True)


class QueueTicket(Base):
    __tablename__ = "queue_ticket"
    id: Mapped[int] = mapped_column(primary_key=True)
    lane_id: Mapped[int] = mapped_column(ForeignKey("queue_lane.id"))
    number: Mapped[int]
    display_code: Mapped[str] = mapped_column(String(8))  # A014
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patient.id"))
    booking_request_id: Mapped[int | None] = mapped_column(ForeignKey("booking_request.id"))
    kind: Mapped[str] = mapped_column(String(8))  # booked | walk_in
    priority: Mapped[str] = mapped_column(String(8), default="normal")  # normal, priority, urgent
    status: Mapped[str] = mapped_column(String(8), default="waiting")
    # waiting, called, serving, done, no_show
    counter_id: Mapped[int | None] = mapped_column(ForeignKey("counter.id"))
    recall_count: Mapped[int] = mapped_column(default=0)
    issued_at: Mapped[datetime] = mapped_column(default=_now)
    called_at: Mapped[datetime | None]
    served_at: Mapped[datetime | None]
    done_at: Mapped[datetime | None]


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    action: Mapped[str] = mapped_column(String(40))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(40))
    details: Mapped[dict | None] = mapped_column(JSON)
    at: Mapped[datetime] = mapped_column(default=_now)
