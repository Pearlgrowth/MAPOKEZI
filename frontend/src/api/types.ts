// Mirrors backend/app/schemas.py (API contract v1, README section 13). Keep in sync.
export type Role = "reception" | "counter" | "nurse" | "lab" | "admin";

/** POST /auth/login response. */
export interface LoginOut { token: string; role: Role; name: string }

export type Priority = "normal" | "check" | "urgent";
export type SlaColour = "green" | "amber" | "red";
export type RequestStatus =
  | "new" | "urgent" | "drafted" | "needs_manual" | "confirmed"
  | "declined" | "checked_in" | "no_show" | "seen";

export interface ParsedFields {
  patient_name: string | null;
  phone: string | null;
  language: "en" | "sw" | "mixed";
  service: string | null;
  preferred_date: string | null;
  preferred_time_window: "morning" | "afternoon" | "evening" | null;
  is_returning_patient: boolean | null;
  reason_summary: string;
  urgency_hint: "none" | "possible" | "likely";
  field_confidence: Record<string, number>;
  missing_fields: string[];
}

export interface RequestSummary {
  id: number;
  channel: string;
  raw_text: string;
  status: RequestStatus;
  priority: Priority;
  age_minutes: number;
  sla_colour: SlaColour;
  created_at: string;
}

export interface RequestDetail extends RequestSummary {
  parsed: ParsedFields | null;
  /** Booked slot once confirmed. CONTRACT EXTENSION (frontend needs it for check-in): ask Phidel to add. */
  slot?: Slot | null;
}

export interface Slot {
  id: number;
  clinic: string;
  doctor: string;
  start_at: string;
  end_at: string;
}

export type TicketPriority = "normal" | "priority" | "urgent";

/** POST /queue/checkin body: a booking (booking_request_id) or a walk-in (walk_in_name). */
export interface CheckinIn {
  lane: string;
  booking_request_id?: number | null;
  phone?: string | null;
  walk_in_name?: string | null;
}

export interface Ticket {
  id: number;
  display_code: string;
  lane: string;
  kind: "booked" | "walk_in";
  priority: TicketPriority;
  status: "waiting" | "called" | "serving" | "done" | "no_show";
  position: number | null;
  wait_estimate_minutes: number | null;
  counter: string | null;
  /** CONTRACT EXTENSION: times this ticket was recalled (max_recalls in config/queue.yaml). */
  recall_count?: number;
}

/** A room or counter. CONTRACT EXTENSION: GET /queue/counters (COUNTER table, README 12). */
export interface Counter { id: number; name: string; lane: string; is_open: boolean }

/** Public board: ticket codes only, never names. */
export interface DisplayData {
  /** called_at: CONTRACT EXTENSION, changes on every call/recall so the board re-announces a recall. */
  now_serving: { code: string; counter: string; called_at?: string }[];
  next_up: string[];
}

export interface Dashboard {
  waiting_requests: number;
  median_minutes_to_confirm: number | null;
  dropped_requests: number;
  median_wait_minutes: number | null;
  served_per_hour: number | null;
}

/** GET /health */
export interface Health {
  status: "ok";
  claude: "enabled" | "disabled" | "unreachable";
  sms: "enabled" | "disabled" | "unreachable";
  demo_mode: boolean;
}

/** GET /audit row. Insert-only on the backend: the UI never edits or deletes. */
export interface AuditEntry {
  id: number;
  staff: string | null;
  action: string;
  entity: string;
  entity_id: string;
  details: Record<string, unknown> | null;
  at: string;
}
