"""API contract v1 (README section 13). Owner: Phidel.
Keep in sync with frontend/src/api/types.ts.
"""
from __future__ import annotations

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
    slot: SlotOut | None = None  # the booked slot once confirmed (used by check-in)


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
    recall_count: int = 0


class CounterOut(BaseModel):
    id: int
    name: str
    lane: str  # lane code, e.g. "DIAB"
    is_open: bool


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
    status: Literal["ok"]
    claude: Literal["enabled", "disabled", "unreachable"]
    sms: Literal["enabled", "disabled", "unreachable"]
    demo_mode: bool


# =========================================================================
# STRETCH (README 13.2) - built only after the scope gate
# =========================================================================

LabStageT = Literal[
    "ordered", "sample_collected", "received_in_lab", "processing", "verified", "ready"
]
TestFlag = Literal["ok", "overdue", "missing"]


# --- module C: result status (status only, never values) ---
class StageEntry(BaseModel):
    stage: LabStageT
    at: datetime


class TestStatusOut(BaseModel):
    lab_test_id: int
    patient_id: int
    patient_name: str
    test_code: str
    test_name: str
    current_stage: LabStageT
    flag: TestFlag
    ordered_at: datetime
    stages: list[StageEntry]


class StageEventIn(BaseModel):
    stage: LabStageT
    at: datetime | None = None


class EscalateIn(BaseModel):
    reason: Literal["overdue", "missing"]
    note: str | None = None


class EscalationOut(BaseModel):
    id: int
    lab_test_id: int
    test_code: str
    reason: Literal["overdue", "missing"]
    status: Literal["open", "resolved"]
    note: str | None
    raised_at: datetime


# --- module D: camp tracker ---
RiskLevelT = Literal["high", "medium", "low"]
ReferralStageT = Literal[
    "not_called", "no_answer", "sms_reminder", "booked", "attended", "no_show", "declined", "lost"
]
CallOutcomeT = Literal["no_answer", "booked", "declined", "wrong_number", "call_back"]


class ReferralOut(BaseModel):
    id: int
    name: str
    phone: str | None
    risk_level: RiskLevelT | None
    stage: ReferralStageT
    attempts: int
    readings: dict | None
    patient_id: int | None
    suggested_patient_id: int | None = None  # fuzzy match for staff to confirm


class CallAttemptIn(BaseModel):
    outcome: CallOutcomeT
    note: str | None = None


class ImportSummary(BaseModel):
    imported: int
    suggested_matches: int


class FunnelOut(BaseModel):
    screened: int
    called: int
    booked: int
    attended: int


# --- module E: hospital-to-hospital transfer ---
TransferStatusT = Literal["created", "sent", "received", "imported", "rejected", "expired"]


class TransferCreateIn(BaseModel):
    facility_registry_code: str
    patient_id: int
    consent_by: str
    reason: str | None = None


class TransferOut(BaseModel):
    id: str
    direction: Literal["outbound", "inbound"]
    facility: str
    patient_id: int | None
    status: TransferStatusT
    created_at: datetime
    expires_at: datetime


class TransferInboundOut(BaseModel):
    id: str
    status: TransferStatusT
    sender: str
    verified: bool


class TransferImportIn(BaseModel):
    patient_id: int
