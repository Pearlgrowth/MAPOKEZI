"""API contract v1 (README section 13). Owner: Phidel - DRAFT until Phidel freezes it.
Keep in sync with frontend/src/api/types.ts.
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Priority = Literal["normal", "check", "urgent"]
SlaColour = Literal["green", "amber", "red"]
RequestStatus = Literal[
    "new", "urgent", "drafted", "needs_manual", "confirmed",
    "declined", "checked_in", "no_show", "seen",
]
TicketStatus = Literal["waiting", "called", "serving", "done", "no_show"]


# --- auth ---
class LoginIn(BaseModel):
    pin: str


class LoginOut(BaseModel):
    token: str
    role: str
    name: str


# --- booking inbox ---
class ParsedFields(BaseModel):
    patient_name: str | None = None
    phone: str | None = None
    language: Literal["en", "sw", "mixed"] = "en"
    service: str | None = None
    preferred_date: str | None = None
    preferred_time_window: Literal["morning", "afternoon", "evening"] | None = None
    is_returning_patient: bool | None = None
    reason_summary: str = ""
    urgency_hint: Literal["none", "possible", "likely"] = "none"
    field_confidence: dict[str, float] = {}
    missing_fields: list[str] = []


class RequestSummary(BaseModel):
    id: int
    channel: str
    raw_text: str
    status: RequestStatus
    priority: Priority
    age_minutes: int
    sla_colour: SlaColour
    created_at: datetime


class RequestDetail(RequestSummary):
    parsed: ParsedFields | None = None


class RequestCreate(BaseModel):
    channel: Literal["web", "phone"]
    raw_text: str
    phone: str | None = None


class RequestPatch(BaseModel):
    parsed: ParsedFields


class ConfirmIn(BaseModel):
    slot_id: int


class DeclineIn(BaseModel):
    reason: str


class SlotOut(BaseModel):
    id: int
    clinic: str
    doctor: str
    start_at: datetime
    end_at: datetime


class SimulateSmsIn(BaseModel):
    from_phone: str
    text: str


# --- queue ---
class CheckinIn(BaseModel):
    lane: str
    booking_request_id: int | None = None
    phone: str | None = None
    walk_in_name: str | None = None


class TicketOut(BaseModel):
    id: int
    display_code: str
    lane: str
    kind: Literal["booked", "walk_in"]
    priority: Literal["normal", "priority", "urgent"]
    status: TicketStatus
    position: int | None = None
    wait_estimate_minutes: int | None = None
    counter: str | None = None


class PriorityIn(BaseModel):
    priority: Literal["normal", "priority", "urgent"]


class DisplayOut(BaseModel):
    """Public board. Ticket codes ONLY - never names or phones."""
    now_serving: list[dict]  # [{"code": "D007", "counter": "Room 3"}]
    next_up: list[str]       # ["D008", "A015", ...]


class DashboardOut(BaseModel):
    waiting_requests: int
    median_minutes_to_confirm: float | None
    dropped_requests: int
    median_wait_minutes: float | None
    served_per_hour: float | None


class AuditOut(BaseModel):
    id: int
    staff: str | None
    action: str
    entity: str
    entity_id: str
    details: dict | None
    at: datetime


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["available", "unavailable"]
    claude: Literal["enabled", "disabled", "unreachable"]
    sms: Literal["enabled", "disabled", "unreachable"]
    demo_mode: bool
