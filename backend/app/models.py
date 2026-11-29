"""SQLAlchemy 2.0 models (owner: Solomon).

``database/schema.sql`` is the source of truth for tables, constraints,
indexes and triggers; ``init_db.py`` builds the database from it. These
models mirror that schema for the ORM, and ``backend/tests/test_database.py``
fails if the two drift apart. Change both together, in the same PR.

Rules enforced here as well as in SQL:
* ``AuditLog`` is insert-only (update/delete raise).
* Timestamps are timezone-aware UTC, stored as ``YYYY-MM-DDTHH:MM:SS``.
* No lab result values exist anywhere in the model.
"""

from __future__ import annotations

import enum
from datetime import UTC, date, datetime
from typing import Any, ClassVar

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    Dialect,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    TypeDecorator,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Mapper, mapped_column, relationship

# ---------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------

_TS_FORMAT = "%Y-%m-%dT%H:%M:%S"


def utcnow() -> datetime:
    return datetime.now(UTC).replace(microsecond=0)


class UtcDateTime(TypeDecorator[datetime]):
    """Aware datetime <-> ``YYYY-MM-DDTHH:MM:SS`` UTC text.

    One fixed format keeps string comparisons in SQL (CHECKs, indexes,
    ``date(ts, '+3 hours')``) correct. Naive datetimes are rejected so a
    local Nairobi time is never stored by mistake.
    """

    impl = String(19)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> str | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime: pass a timezone-aware datetime (UTC)")
        return value.astimezone(UTC).strftime(_TS_FORMAT)

    def process_result_value(self, value: str | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return datetime.fromisoformat(value).replace(tzinfo=UTC)


def _enum(e: type[enum.Enum]) -> Enum:
    return Enum(
        e,
        native_enum=False,
        create_constraint=False,  # the CHECK lives in schema.sql
        validate_strings=True,
        length=None,
        values_callable=lambda members: [m.value for m in members],
    )


# ---------------------------------------------------------------------
# Enums (shared with routers, services and the frontend contract)
# ---------------------------------------------------------------------


class StaffRole(enum.StrEnum):
    RECEPTION = "reception"
    COUNTER = "counter"
    NURSE = "nurse"
    LAB = "lab"
    ADMIN = "admin"


class Language(enum.StrEnum):
    EN = "en"
    SW = "sw"


class Channel(enum.StrEnum):
    SMS = "sms"
    WEB = "web"
    PHONE = "phone"
    SIMULATED = "simulated"
    CAMP = "camp"
    TRANSFER = "transfer"


class RequestPriority(enum.StrEnum):
    NORMAL = "normal"
    CHECK = "check"
    URGENT = "urgent"


class RequestStatus(enum.StrEnum):
    NEW = "new"
    URGENT = "urgent"
    NEEDS_MANUAL = "needs_manual"
    DRAFTED = "drafted"
    CONFIRMED = "confirmed"
    DECLINED = "declined"
    CHECKED_IN = "checked_in"
    SEEN = "seen"
    NO_SHOW = "no_show"


OPEN_REQUEST_STATUSES = frozenset(
    {RequestStatus.NEW, RequestStatus.URGENT, RequestStatus.NEEDS_MANUAL, RequestStatus.DRAFTED}
)
BOOKED_REQUEST_STATUSES = frozenset(
    {RequestStatus.CONFIRMED, RequestStatus.CHECKED_IN, RequestStatus.SEEN, RequestStatus.NO_SHOW}
)


class TicketKind(enum.StrEnum):
    BOOKED = "booked"
    WALK_IN = "walk_in"


class TicketPriority(enum.StrEnum):
    NORMAL = "normal"
    PRIORITY = "priority"
    URGENT = "urgent"


class TicketStatus(enum.StrEnum):
    WAITING = "waiting"
    CALLED = "called"
    SERVING = "serving"
    DONE = "done"
    NO_SHOW = "no_show"


class LabStage(enum.StrEnum):
    ORDERED = "ordered"
    SAMPLE_COLLECTED = "sample_collected"
    RECEIVED_IN_LAB = "received_in_lab"
    PROCESSING = "processing"
    VERIFIED = "verified"
    READY = "ready"


class EscalationReason(enum.StrEnum):
    OVERDUE = "overdue"
    MISSING = "missing"


class EscalationStatus(enum.StrEnum):
    OPEN = "open"
    RESOLVED = "resolved"


class RiskLevel(enum.StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ReferralStage(enum.StrEnum):
    NOT_CALLED = "not_called"
    NO_ANSWER = "no_answer"
    SMS_REMINDER = "sms_reminder"
    BOOKED = "booked"
    ATTENDED = "attended"
    NO_SHOW = "no_show"
    DECLINED = "declined"
    LOST = "lost"


class CallOutcome(enum.StrEnum):
    NO_ANSWER = "no_answer"
    BOOKED = "booked"
    DECLINED = "declined"
    WRONG_NUMBER = "wrong_number"
    CALL_BACK = "call_back"


class TransferDirection(enum.StrEnum):
    OUTBOUND = "outbound"
    INBOUND = "inbound"


class TransferStatus(enum.StrEnum):
    CREATED = "created"
    SENT = "sent"
    RECEIVED = "received"
    IMPORTED = "imported"
    REJECTED = "rejected"
    EXPIRED = "expired"


# ---------------------------------------------------------------------
# Base
# ---------------------------------------------------------------------


class Base(DeclarativeBase):
    type_annotation_map: ClassVar = {datetime: UtcDateTime(), date: Date(), dict[str, Any]: JSON()}


# ---------------------------------------------------------------------
# Core: shared
# ---------------------------------------------------------------------


class AppSetting(Base):
    __tablename__ = "app_setting"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    role: Mapped[StaffRole] = mapped_column(_enum(StaffRole))
    pin_hash: Mapped[str] = mapped_column(Text)  # bcrypt/argon2 hash, never the PIN
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    def __repr__(self) -> str:  # never print pin_hash
        return f"Staff(id={self.id!r}, role={self.role!r})"


class Patient(Base):
    __tablename__ = "patient"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)  # E.164, use phone.normalise_phone
    dob: Mapped[date | None]
    language: Mapped[Language] = mapped_column(_enum(Language), default=Language.EN)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)

    booking_requests: Mapped[list[BookingRequest]] = relationship(back_populates="patient")

    def __repr__(self) -> str:  # no names or phones in logs
        return f"Patient(id={self.id!r})"


class AuditLog(Base):
    """Insert-only. Write through Phidel's ``audit.py``; never update or delete."""

    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    action: Mapped[str] = mapped_column(Text)
    entity: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict[str, Any] | None]
    at: Mapped[datetime] = mapped_column(default=utcnow)


class AuditLogIsInsertOnly(RuntimeError):
    pass


@event.listens_for(AuditLog, "before_update")
@event.listens_for(AuditLog, "before_delete")
def _block_audit_change(_mapper: Mapper[Any], _conn: Any, _target: AuditLog) -> None:
    raise AuditLogIsInsertOnly("audit_log is insert-only")


# ---------------------------------------------------------------------
# Core module A: Booking inbox
# ---------------------------------------------------------------------


class Clinic(Base):
    __tablename__ = "clinic"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)

    slots: Mapped[list[Slot]] = relationship(back_populates="clinic")


class Slot(Base):
    __tablename__ = "slot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    clinic_id: Mapped[int] = mapped_column(ForeignKey("clinic.id"))
    doctor: Mapped[str | None] = mapped_column(Text)
    start_at: Mapped[datetime]
    end_at: Mapped[datetime]
    # Maintained by DB triggers from booking_request. Read it, don't set it.
    is_booked: Mapped[bool] = mapped_column(Boolean, default=False)

    clinic: Mapped[Clinic] = relationship(back_populates="slots")


class BookingRequest(Base):
    __tablename__ = "booking_request"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patient.id"))
    channel: Mapped[Channel] = mapped_column(_enum(Channel))
    from_phone: Mapped[str | None] = mapped_column(Text)
    raw_text: Mapped[str | None] = mapped_column(Text)
    parsed_json: Mapped[dict[str, Any] | None]
    confidence: Mapped[float | None] = mapped_column(Float)
    priority: Mapped[RequestPriority] = mapped_column(
        _enum(RequestPriority), default=RequestPriority.NORMAL
    )
    status: Mapped[RequestStatus] = mapped_column(_enum(RequestStatus), default=RequestStatus.NEW)
    owner_staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    slot_id: Mapped[int | None] = mapped_column(ForeignKey("slot.id"))
    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("booking_request.id"))
    decline_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    confirmed_at: Mapped[datetime | None]

    patient: Mapped[Patient | None] = relationship(back_populates="booking_requests")
    slot: Mapped[Slot | None] = relationship()
    owner: Mapped[Staff | None] = relationship()
    ticket: Mapped[QueueTicket | None] = relationship(back_populates="booking_request")


# ---------------------------------------------------------------------
# Core module B: Check-in queue tickets
# ---------------------------------------------------------------------


class QueueLane(Base):
    __tablename__ = "queue_lane"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(Text, unique=True)
    prefix: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    clinic_id: Mapped[int | None] = mapped_column(ForeignKey("clinic.id"))

    counters: Mapped[list[Counter]] = relationship(back_populates="lane")


class Counter(Base):
    __tablename__ = "counter"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lane_id: Mapped[int] = mapped_column(ForeignKey("queue_lane.id"))
    name: Mapped[str] = mapped_column(Text)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)

    lane: Mapped[QueueLane] = relationship(back_populates="counters")


class QueueTicket(Base):
    __tablename__ = "queue_ticket"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lane_id: Mapped[int] = mapped_column(ForeignKey("queue_lane.id"))
    number: Mapped[int] = mapped_column(Integer)
    display_code: Mapped[str] = mapped_column(Text)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patient.id"))
    booking_request_id: Mapped[int | None] = mapped_column(ForeignKey("booking_request.id"))
    kind: Mapped[TicketKind] = mapped_column(_enum(TicketKind))
    priority: Mapped[TicketPriority] = mapped_column(
        _enum(TicketPriority), default=TicketPriority.NORMAL
    )
    status: Mapped[TicketStatus] = mapped_column(_enum(TicketStatus), default=TicketStatus.WAITING)
    counter_id: Mapped[int | None] = mapped_column(ForeignKey("counter.id"))
    recall_count: Mapped[int] = mapped_column(Integer, default=0)
    issued_at: Mapped[datetime] = mapped_column(default=utcnow)
    called_at: Mapped[datetime | None]
    served_at: Mapped[datetime | None]
    done_at: Mapped[datetime | None]

    lane: Mapped[QueueLane] = relationship()
    counter: Mapped[Counter | None] = relationship()
    patient: Mapped[Patient | None] = relationship()
    booking_request: Mapped[BookingRequest | None] = relationship(back_populates="ticket")


def ticket_display_code(prefix: str, number: int) -> str:
    """``("A", 14)`` -> ``"A014"``."""
    return f"{prefix}{number:03d}"


# ---------------------------------------------------------------------
# Stretch module C: Result status (status only, never values)
# ---------------------------------------------------------------------


class TestCatalog(Base):
    __tablename__ = "test_catalog"
    __test__ = False  # not a pytest class

    code: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    ready_within_hours: Mapped[int] = mapped_column(Integer)


class LabTest(Base):
    __tablename__ = "lab_test"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient.id"))
    test_code: Mapped[str] = mapped_column(ForeignKey("test_catalog.code"))
    ordered_at: Mapped[datetime]
    current_stage: Mapped[LabStage] = mapped_column(_enum(LabStage), default=LabStage.ORDERED)

    events: Mapped[list[TestEvent]] = relationship(
        back_populates="lab_test", order_by="TestEvent.at"
    )


class TestEvent(Base):
    __tablename__ = "test_event"
    __test__ = False

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lab_test_id: Mapped[int] = mapped_column(ForeignKey("lab_test.id"))
    stage: Mapped[LabStage] = mapped_column(_enum(LabStage))
    at: Mapped[datetime]
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))

    lab_test: Mapped[LabTest] = relationship(back_populates="events")


class Escalation(Base):
    __tablename__ = "escalation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lab_test_id: Mapped[int] = mapped_column(ForeignKey("lab_test.id"))
    raised_by: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    reason: Mapped[EscalationReason] = mapped_column(_enum(EscalationReason))
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[EscalationStatus] = mapped_column(
        _enum(EscalationStatus), default=EscalationStatus.OPEN
    )
    raised_at: Mapped[datetime] = mapped_column(default=utcnow)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    resolved_at: Mapped[datetime | None]


# ---------------------------------------------------------------------
# Stretch module D: Camp tracker
# ---------------------------------------------------------------------


class Camp(Base):
    __tablename__ = "camp"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    held_on: Mapped[date]
    location: Mapped[str | None] = mapped_column(Text)

    referrals: Mapped[list[CampReferral]] = relationship(back_populates="camp")


class CampReferral(Base):
    __tablename__ = "camp_referral"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    camp_id: Mapped[int] = mapped_column(ForeignKey("camp.id"))
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patient.id"))
    name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    readings: Mapped[dict[str, Any] | None]
    risk_level: Mapped[RiskLevel | None] = mapped_column(_enum(RiskLevel))
    stage: Mapped[ReferralStage] = mapped_column(
        _enum(ReferralStage), default=ReferralStage.NOT_CALLED
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    booking_request_id: Mapped[int | None] = mapped_column(ForeignKey("booking_request.id"))

    camp: Mapped[Camp] = relationship(back_populates="referrals")
    call_attempts: Mapped[list[CallAttempt]] = relationship(back_populates="referral")


class CallAttempt(Base):
    __tablename__ = "call_attempt"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referral_id: Mapped[int] = mapped_column(ForeignKey("camp_referral.id"))
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    outcome: Mapped[CallOutcome] = mapped_column(_enum(CallOutcome))
    note: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(default=utcnow)

    referral: Mapped[CampReferral] = relationship(back_populates="call_attempts")


# ---------------------------------------------------------------------
# Stretch module E: Hospital-to-hospital transfer
# ---------------------------------------------------------------------


class Facility(Base):
    __tablename__ = "facility"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    registry_code: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    sign_public_key: Mapped[str] = mapped_column(Text)  # public keys only; private keys live outside the DB
    box_public_key: Mapped[str] = mapped_column(Text)
    is_self: Mapped[bool] = mapped_column(Boolean, default=False)


class Transfer(Base):
    __tablename__ = "transfer"

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # package UUID
    direction: Mapped[TransferDirection] = mapped_column(_enum(TransferDirection))
    facility_id: Mapped[int] = mapped_column(ForeignKey("facility.id"))
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patient.id"))
    consent_by: Mapped[str | None] = mapped_column(Text)
    consent_at: Mapped[datetime | None]
    status: Mapped[TransferStatus] = mapped_column(
        _enum(TransferStatus), default=TransferStatus.CREATED
    )
    reject_reason: Mapped[str | None] = mapped_column(Text)
    booking_request_id: Mapped[int | None] = mapped_column(ForeignKey("booking_request.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    expires_at: Mapped[datetime]
    imported_at: Mapped[datetime | None]

    facility: Mapped[Facility] = relationship()
