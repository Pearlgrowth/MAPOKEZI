// API client. Owner: Pearl. Set VITE_USE_MOCKS=true to build UI before the API is ready:
// calls then go to the in-memory mock backend in mockServer.ts instead of FastAPI.
import type { AuditEntry, CallOutcome, CheckinIn, Counter, Dashboard, DisplayData, EscalationOut, Funnel, Health, ImportSummary, LabStage, LoginOut, ParsedFields, Referral, RequestDetail, RequestSummary, Role, Slot, TestStatus, Ticket, TicketPriority, Transfer, TransferInbound } from "./types";

const BASE = "/api/v1";
const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === "true";

/** HTTP error with the status code, so callers can tell "wrong PIN" (401) from "server down". */
export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

// Called on any 401 except the login call itself, so an expired token logs the user out.
let onUnauthorized: () => void = () => {};
export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn; };

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const token = sessionToken();
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  });
  if (!res.ok) {
    if (res.status === 401 && path !== "/auth/login") onUnauthorized();
    throw new ApiError(res.status, await res.text());
  }
  return res.json() as Promise<T>;
}

// Multipart upload (camp CSV/Excel). No JSON content-type: the browser sets the boundary.
async function upload<T>(path: string, body: FormData): Promise<T> {
  const token = sessionToken();
  const res = await fetch(`${BASE}${path}`, { method: "POST", body, headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) { if (res.status === 401) onUnauthorized(); throw new ApiError(res.status, await res.text()); }
  return res.json() as Promise<T>;
}

// Token lives in memory only (never localStorage): closing the tab logs the user out.
// The React side of this is src/auth.tsx.
let _token: string | null = null;
export const setToken = (t: string | null) => { _token = t; };
const sessionToken = () => _token;

const realApi = {
  login: (pin: string) => http<LoginOut>("/auth/login", { method: "POST", body: JSON.stringify({ pin }) }),
  health: () => http<Health>("/health"),
  listRequests: () => http<RequestSummary[]>("/requests"),
  simulateSms: (from_phone: string, text: string) =>
    http<unknown>("/dev/simulate-sms", { method: "POST", body: JSON.stringify({ from_phone, text }) }),
  getRequest: (id: number) => http<RequestDetail>(`/requests/${id}`),
  updateRequest: (id: number, parsed: ParsedFields) =>
    http<RequestDetail>(`/requests/${id}`, { method: "PATCH", body: JSON.stringify({ parsed }) }),
  reparse: (id: number) => http<RequestDetail>(`/requests/${id}/reparse`, { method: "POST" }),
  freeSlots: (clinic: string) => http<Slot[]>(`/slots?clinic=${encodeURIComponent(clinic)}`),
  /** Staff action only: called from the Confirm dialog, never automatically. */
  confirm: (id: number, slot_id: number) =>
    http<RequestDetail>(`/requests/${id}/confirm`, { method: "POST", body: JSON.stringify({ slot_id }) }),
  decline: (id: number, reason: string) =>
    http<RequestDetail>(`/requests/${id}/decline`, { method: "POST", body: JSON.stringify({ reason }) }),
  queue: (lane: string) => http<Ticket[]>(`/queue/${lane}`),
  /** Today's bookings for a phone. CONTRACT EXTENSION: needs a `phone` filter on GET /requests (ask Phidel). */
  findBookings: (phone: string) => http<RequestDetail[]>(`/requests?status=confirmed&phone=${encodeURIComponent(phone)}`),
  /** CONTRACT EXTENSION: GET /queue/counters. */
  counters: () => http<Counter[]>("/queue/counters"),
  /** Staff action: the person at the counter presses Call next. Returns null when nobody is waiting. */
  callNext: (counterId: number) => http<Ticket | null>(`/queue/counters/${counterId}/call-next`, { method: "POST" }),
  ticketAction: (ticketId: number, action: "recall" | "skip" | "start" | "done") =>
    http<Ticket>(`/queue/tickets/${ticketId}/${action}`, { method: "POST" }),
  checkin: (body: CheckinIn) => http<Ticket>("/queue/checkin", { method: "POST", body: JSON.stringify(body) }),
  /** Check-in has no priority field, so staff-set priority is applied right after. */
  setPriority: (ticketId: number, priority: TicketPriority) =>
    http<Ticket>(`/queue/tickets/${ticketId}/priority`, { method: "PATCH", body: JSON.stringify({ priority }) }),
  display: () => http<DisplayData>("/display"),
  dashboard: () => http<Dashboard>("/dashboard"),
  /** Read-only. Newest first. */
  audit: (params: { entity?: string; from?: string }) => {
    const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][]);
    return http<AuditEntry[]>(`/audit${q.size ? `?${q}` : ""}`);
  },

  // --- stretch: result status (Module C) ---
  searchResults: (q: string) => http<TestStatus[]>(`/results/search?q=${encodeURIComponent(q)}`),
  recordStage: (testId: number, stage: LabStage) =>
    http<TestStatus>(`/tests/${testId}/events`, { method: "POST", body: JSON.stringify({ stage }) }),
  escalate: (testId: number, reason: "overdue" | "missing", note?: string) =>
    http<EscalationOut>(`/tests/${testId}/escalate`, { method: "POST", body: JSON.stringify({ reason, note: note ?? null }) }),
  escalations: (status = "open") => http<EscalationOut[]>(`/escalations?status=${status}`),

  // --- stretch: camp tracker (Module D) ---
  importCamp: (campId: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return upload<ImportSummary>(`/camps/${campId}/import`, fd);
  },
  referrals: (campId: number, stage?: string) =>
    http<Referral[]>(`/camps/${campId}/referrals${stage ? `?stage=${encodeURIComponent(stage)}` : ""}`),
  logCall: (referralId: number, outcome: CallOutcome, note?: string) =>
    http<Referral>(`/referrals/${referralId}/attempts`, { method: "POST", body: JSON.stringify({ outcome, note: note ?? null }) }),
  funnel: (campId: number) => http<Funnel>(`/camps/${campId}/funnel`),

  // --- stretch: hospital-to-hospital transfer (Module E) ---
  createTransfer: (facility_registry_code: string, patient_id: number, consent_by: string, reason?: string) =>
    http<Transfer>("/transfers", { method: "POST", body: JSON.stringify({ facility_registry_code, patient_id, consent_by, reason: reason ?? null }) }),
  transferFile: (id: string) => http<{ id: string; package: string }>(`/transfers/${id}/file`),
  inboundTransfer: (pkg: string) => http<TransferInbound>("/transfers/inbound", { method: "POST", body: JSON.stringify({ package: pkg }) }),
  importTransfer: (id: string, patient_id: number) =>
    http<Transfer>(`/transfers/${id}/import`, { method: "POST", body: JSON.stringify({ patient_id }) }),
};

export type Api = typeof realApi;

// Mock mode: same calls, answered by mockServer.ts. USE_MOCKS is fixed at build time, so with mocks off
// this branch (and the dynamic import) is removed from the production bundle entirely.
const mockedApi = (): Api => Object.fromEntries(
  Object.keys(realApi).map((k) => [k, (...args: unknown[]) =>
    import("./mockServer").then(({ mockApi }) => (mockApi[k as keyof Api] as (...a: unknown[]) => unknown)(...args))]),
) as Api;

export const api: Api = USE_MOCKS ? mockedApi() : realApi;
