// Mirrors backend/app/schemas.py (API contract v1, README section 13). Keep in sync.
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
}

export interface Slot {
  id: number;
  clinic: string;
  doctor: string;
  start_at: string;
  end_at: string;
}

export interface Ticket {
  id: number;
  display_code: string;
  lane: string;
  kind: "booked" | "walk_in";
  priority: "normal" | "priority" | "urgent";
  status: "waiting" | "called" | "serving" | "done" | "no_show";
  position: number | null;
  wait_estimate_minutes: number | null;
  counter: string | null;
}

/** Public board: ticket codes only, never names. */
export interface DisplayData {
  now_serving: { code: string; counter: string }[];
  next_up: string[];
}

export interface Dashboard {
  waiting_requests: number;
  median_minutes_to_confirm: number | null;
  dropped_requests: number;
  median_wait_minutes: number | null;
  served_per_hour: number | null;
}
