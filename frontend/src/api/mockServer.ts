// In-memory mock backend for VITE_USE_MOCKS=true (build the UI before the API is ready).
// Loaded with a dynamic import from client.ts ONLY in mock mode, so a production build
// (VITE_USE_MOCKS=false) contains none of this code or its fictional data.
import requestsSeed from "./mocks/requests.json";
import slotsSeed from "./mocks/slots.json";
import ticketsSeed from "./mocks/tickets.json";
import dashboard from "./mocks/dashboard.json";
import { ApiError, type Api } from "./client";
import type { AuditEntry, CheckinIn, Counter, Dashboard, DisplayData, Health, LoginOut, ParsedFields, RequestDetail, RequestSummary, Role, Slot, Ticket, TicketPriority } from "./types";

const mock = <T,>(data: unknown) => Promise.resolve(data as T);

// Mock mode keeps requests in memory so Simulate SMS adds a row until the page reloads.
const requests = structuredClone(requestsSeed) as RequestDetail[];
const mockSimulateSms = (text: string) => {
  // The real backend runs the danger-word check and parser; the mock just files it as new.
  requests.push({
    id: Math.max(0, ...requests.map((r) => r.id)) + 1, channel: "simulated", raw_text: text,
    status: "new", priority: "normal", age_minutes: 0, sla_colour: "green",
    created_at: new Date().toISOString(), parsed: null,
  });
  audit("create", "request", requests[requests.length - 1].id, { channel: "simulated" });
  return mock<void>(undefined);
};

// Mock versions of the inbox actions, mirroring the backend rules: one booking per slot (409 if taken),
// only open requests can be confirmed or declined.
const slots = structuredClone(slotsSeed) as Slot[];
const OPEN_STATUSES = ["new", "urgent", "drafted", "needs_manual"];
const findMock = (id: number) => {
  const r = requests.find((x) => x.id === id);
  if (!r) throw new ApiError(404, "request not found");
  return r;
};
const mockAct = <T,>(fn: () => T): Promise<T> => {
  try { return Promise.resolve(structuredClone(fn())); } catch (e) { return Promise.reject(e); }
};
const mockConfirm = (id: number, slot_id: number) => mockAct(() => {
  const r = findMock(id);
  if (!OPEN_STATUSES.includes(r.status)) throw new ApiError(409, "request is not open");
  const i = slots.findIndex((s) => s.id === slot_id);
  if (i < 0) throw new ApiError(409, "slot already booked");
  r.slot = slots.splice(i, 1)[0];
  r.status = "confirmed";
  audit("confirm", "request", id, { slot_id, start_at: r.slot.start_at });
  return r;
});
const mockDecline = (id: number, reason: string) => mockAct(() => {
  const r = findMock(id);
  if (!OPEN_STATUSES.includes(r.status)) throw new ApiError(409, "request is not open");
  r.status = "declined";
  audit("decline", "request", id, { reason });
  return r;
});
// Mock queue: ticket = lane prefix + next daily number; wait estimate is a flat 8 min per person ahead
// (the real estimate comes from recent service times in the backend queue engine).
const tickets = structuredClone(ticketsSeed) as Ticket[];
const PREFIX: Record<string, string> = { GOPD: "A", DIAB: "D", HTN: "H", ANC: "M" };
const mockCheckin = (body: CheckinIn) => mockAct(() => {
  if (body.booking_request_id != null) {
    const r = findMock(body.booking_request_id);
    if (r.status !== "confirmed") throw new ApiError(409, "already checked in or not booked");
    r.status = "checked_in";
  }
  const lane = tickets.filter((t) => t.lane === body.lane);
  const next = Math.max(0, ...lane.map((t) => Number(t.display_code.slice(1)))) + 1;
  const position = lane.filter((t) => t.status === "waiting").length + 1;
  const ticket: Ticket = {
    id: Math.max(0, ...tickets.map((t) => t.id)) + 1,
    display_code: `${PREFIX[body.lane] ?? "X"}${String(next).padStart(3, "0")}`,
    lane: body.lane, kind: body.booking_request_id != null ? "booked" : "walk_in",
    priority: "normal", status: "waiting", position, wait_estimate_minutes: position * 8, counter: null,
  };
  tickets.push(ticket);
  join(ticket);
  audit("checkin", "ticket", ticket.display_code, { lane: body.lane, booking_request_id: body.booking_request_id ?? null });
  renumber(body.lane);
  return ticket;
});
// Fictional rooms, one or more per lane (README: 6 counters).
const COUNTERS: Counter[] = [
  { id: 1, name: "Room 1", lane: "GOPD", is_open: true }, { id: 2, name: "Room 2", lane: "GOPD", is_open: true },
  { id: 3, name: "Room 3", lane: "DIAB", is_open: true }, { id: 4, name: "Room 4", lane: "HTN", is_open: true },
  { id: 5, name: "Room 5", lane: "ANC", is_open: true }, { id: 6, name: "Room 6", lane: "DIAB", is_open: false },
];
const MAX_RECALLS = 3;
const PRIO_RANK = { urgent: 0, priority: 1, normal: 2 } as const;
// Simplified mock order: urgent, priority, then first in line. The real rule (booked slots, every 3rd
// call to the longest-waiting walk-in) lives in the backend queue engine.
// Order of joining the line; a skipped ticket rejoins at the back.
const joined = new Map<number, number>();
let joinSeq = 0;
const join = (t: Ticket) => joined.set(t.id, ++joinSeq);
[...tickets].sort((a, b) => a.id - b.id).forEach(join); // seeded tickets joined first
const waitingInOrder = (lane: string) =>
  tickets.filter((t) => t.lane === lane && t.status === "waiting")
    .sort((a, b) => PRIO_RANK[a.priority] - PRIO_RANK[b.priority] || joined.get(a.id)! - joined.get(b.id)!);
const renumber = (lane: string) => waitingInOrder(lane).forEach((t, i) => { t.position = i + 1; t.wait_estimate_minutes = (i + 1) * 8; });
const ticketById = (id: number) => {
  const t = tickets.find((x) => x.id === id);
  if (!t) throw new ApiError(404, "ticket not found");
  return t;
};
const leaveQueue = (t: Ticket) => { t.position = null; t.wait_estimate_minutes = null; };
// Public board, built from the mock tickets: codes and room names only.
const calledAt = new Map<number, string>();
const mockDisplay = (): Promise<DisplayData> => mockAct(() => ({
  now_serving: tickets
    .filter((t) => (t.status === "called" || t.status === "serving") && t.counter)
    .map((t) => ({ code: t.display_code, counter: t.counter!, called_at: calledAt.get(t.id) })),
  next_up: Object.keys(PREFIX).flatMap((lane) => waitingInOrder(lane))
    .sort((a, b) => PRIO_RANK[a.priority] - PRIO_RANK[b.priority] || joined.get(a.id)! - joined.get(b.id)!)
    .map((t) => t.display_code),
}));

const mockCallNext = (counterId: number) => mockAct(() => {
  const c = COUNTERS.find((x) => x.id === counterId);
  if (!c) throw new ApiError(404, "counter not found");
  if (tickets.some((t) => t.counter === c.name && (t.status === "called" || t.status === "serving"))) throw new ApiError(409, "counter busy");
  const t = waitingInOrder(c.lane)[0];
  if (!t) return null;
  Object.assign(t, { status: "called", counter: c.name, recall_count: 0 });
  calledAt.set(t.id, new Date().toISOString());
  audit("call", "ticket", t.display_code, { counter: c.name });
  leaveQueue(t);
  renumber(c.lane);
  return t;
});
const mockTicketAction = (id: number, action: "recall" | "skip" | "start" | "done") => mockAct(() => {
  const t = ticketById(id);
  const counter = t.counter; // kept for the audit entry: no-show and skip clear it
  const need = action === "done" ? "serving" : "called";
  if (t.status !== need) throw new ApiError(409, `ticket is ${t.status}`);
  if (action === "recall") {
    t.recall_count = (t.recall_count ?? 0) + 1;
    calledAt.set(t.id, new Date().toISOString());
    if (t.recall_count > MAX_RECALLS) { t.status = "no_show"; t.counter = null; }
  } else if (action === "skip") {
    Object.assign(t, { status: "waiting", counter: null });
    join(t);
    renumber(t.lane);
  } else if (action === "start") t.status = "serving";
  else { t.status = "done"; }
  audit(t.status === "no_show" ? "no_show" : action, "ticket", t.display_code, { counter });
  return t;
});

const mockSetPriority = (id: number, priority: TicketPriority) => mockAct(() => {
  const t = tickets.find((x) => x.id === id);
  if (!t) throw new ApiError(404, "ticket not found");
  audit("set_priority", "ticket", t.display_code, { before: t.priority, after: priority });
  t.priority = priority;
  renumber(t.lane);
  return t;
});
const mockFindBookings = (phone: string) =>
  mockAct(() => requests.filter((r) => r.status === "confirmed" && r.parsed?.phone === phone));

const mockPatch = (id: number, parsed: ParsedFields) => mockAct(() => {
  const r = findMock(id);
  audit("update", "request", id, { before: r.parsed, after: parsed });
  r.parsed = parsed;
  if (r.status === "needs_manual") r.status = "drafted";
  return r;
});

// Mock audit trail: every mock action below records who did what, newest last (insert-only).
const auditLog: AuditEntry[] = [];
let mockStaff: string | null = null;
const audit = (action: string, entity: string, entity_id: number | string, details: Record<string, unknown> | null = null) =>
  auditLog.push({ id: auditLog.length + 1, staff: mockStaff, action, entity, entity_id: String(entity_id), details, at: new Date().toISOString() });

// Mock mode only. Fictional demo PINs from README 23.3. Unknown PINs are rejected.
const MOCK_STAFF: Record<string, Role> = { "1111": "reception", "2222": "counter", "3333": "nurse", "4444": "lab", "5555": "admin" };
const mockLogin = (pin: string): Promise<LoginOut> => {
  const role = MOCK_STAFF[pin];
  if (role) { mockStaff = `Demo ${role}`; audit("login", "staff", role); }
  return role
    ? mock<LoginOut>({ token: "mock-token", role, name: `Demo ${role}` })
    : Promise.reject(new ApiError(401, "Wrong PIN"));
};

export const mockApi: Api = {
  login: mockLogin,
  // Mock mode pretends the SMS gateway is on so the full demo flow shows; nothing is really sent.
  health: () => mock<Health>({ status: "ok", claude: "disabled", sms: "enabled", demo_mode: true }),
  listRequests: () => mock<RequestSummary[]>([...requests]),
  simulateSms: (_from_phone: string, text: string) => mockSimulateSms(text),
  getRequest: (id: number) => mockAct(() => findMock(id)),
  updateRequest: mockPatch,
  reparse: (id: number) => mockAct(() => findMock(id)), // mock parser is "offline": returns the request unchanged
  freeSlots: (clinic: string) => mock<Slot[]>(slots.filter((s) => s.clinic === clinic)),
  confirm: mockConfirm,
  decline: mockDecline,
  queue: (lane: string) => mock<Ticket[]>(tickets.filter((t) => t.lane === lane)),
  findBookings: mockFindBookings,
  counters: () => mock<Counter[]>(COUNTERS),
  callNext: mockCallNext,
  ticketAction: mockTicketAction,
  checkin: mockCheckin,
  setPriority: mockSetPriority,
  display: mockDisplay,
  // Only "waiting" is computed from mock data; the rest stays null ("—"): never invent numbers.
  dashboard: () => mock<Dashboard>({ ...dashboard, waiting_requests: requests.filter((r) => OPEN_STATUSES.includes(r.status)).length }),
  audit: (params: { entity?: string; from?: string }) => mockAct(() => auditLog
    .filter((a) => (!params.entity || a.entity === params.entity) && (!params.from || a.at >= params.from))
    .slice().reverse()),

  // Stretch modules have no mock data: they are demoed against the real backend only.
  searchResults: () => Promise.reject(new Error("stretch: run against the real backend")),
  recordStage: () => Promise.reject(new Error("stretch: real backend")),
  escalate: () => Promise.reject(new Error("stretch: real backend")),
  escalations: () => Promise.reject(new Error("stretch: real backend")),
  importCamp: () => Promise.reject(new Error("stretch: real backend")),
  referrals: () => Promise.reject(new Error("stretch: real backend")),
  logCall: () => Promise.reject(new Error("stretch: real backend")),
  funnel: () => Promise.reject(new Error("stretch: real backend")),
  createTransfer: () => Promise.reject(new Error("stretch: real backend")),
  transferFile: () => Promise.reject(new Error("stretch: real backend")),
  inboundTransfer: () => Promise.reject(new Error("stretch: real backend")),
  importTransfer: () => Promise.reject(new Error("stretch: real backend")),
};
